import asyncio
from typing import Dict, Optional
from sqlalchemy.orm import Session
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sys
import os

# Add ai-services to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'ai-services'))

from document_processor import DocumentProcessor, BiometricVerifier
from risk_engine import RiskAssessmentEngine, ComplianceScreening
from models import KYCApplication, Document, Verification, RiskAssessment
from database import DATABASE_URL
from celery_app import process_document_task, assess_risk_task

class KYCService:
    """
    Main KYC service orchestrating all verification processes
    """

    def __init__(self):
        self.document_processor = DocumentProcessor()
        self.biometric_verifier = BiometricVerifier()
        self.risk_engine = RiskAssessmentEngine()
        self.compliance_screening = ComplianceScreening()

        # Database session for service operations
        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        self.db_session = SessionLocal

    async def process_document_async(self, document_id: str, file_path: str):
        """
        Process document asynchronously using Celery
        """
        # Queue the document processing task
        task = process_document_task.delay(document_id, file_path)
        return {"task_id": task.id, "status": "queued"}

    def process_document_sync(self, document_id: str, file_path: str) -> Dict:
        """
        Process document synchronously (for testing/demo)
        """
        try:
            # Process document using AI
            processing_result = self.document_processor.process_document(file_path)

            # Update document record in database
            with self.db_session() as db:
                document = db.query(Document).filter(Document.id == document_id).first()
                if document:
                    document.extracted_data = processing_result.get('structured_data', {})
                    document.quality_score = processing_result.get('quality_score', 0.0)
                    document.authenticity_score = processing_result.get('authenticity_score', 0.0)
                    document.processing_status = "completed" if processing_result.get('success') else "failed"

                    db.commit()

                    # Update application completion percentage
                    self._update_completion_percentage(document.kyc_application_id, db)

            return processing_result

        except Exception as e:
            # Update document status to failed
            with self.db_session() as db:
                document = db.query(Document).filter(Document.id == document_id).first()
                if document:
                    document.processing_status = "failed"
                    db.commit()

            return {
                "success": False,
                "error": str(e)
            }

    async def verify_biometric(self, application_id: str, selfie_path: str) -> Dict:
        """
        Perform biometric verification
        """
        try:
            with self.db_session() as db:
                # Get application and associated documents
                application = db.query(KYCApplication).filter(
                    KYCApplication.id == application_id
                ).first()

                if not application:
                    return {"success": False, "error": "Application not found"}

                # Find document with face data
                documents = db.query(Document).filter(
                    Document.kyc_application_id == application_id,
                    Document.processing_status == "completed"
                ).all()

                document_with_face = None
                face_encoding = None

                for doc in documents:
                    extracted_data = doc.extracted_data or {}
                    face_data = extracted_data.get('face_data', {})
                    if face_data.get('face_found') and face_data.get('face_encoding'):
                        document_with_face = doc
                        face_encoding = face_data['face_encoding']
                        break

                if not face_encoding:
                    return {
                        "success": False,
                        "error": "No face found in identity documents"
                    }

                # Perform face matching
                face_match_result = self.biometric_verifier.verify_face_match(
                    face_encoding, selfie_path
                )

                # Perform liveness detection
                liveness_result = self.biometric_verifier.detect_liveness(selfie_path)

                # Create verification record
                verification = Verification(
                    kyc_application_id=application_id,
                    verification_type="biometric",
                    status="verified" if (face_match_result.get('match') and liveness_result.get('is_live')) else "failed",
                    confidence_score=(face_match_result.get('confidence', 0) + liveness_result.get('confidence', 0)) / 2,
                    verification_data={
                        "face_match": face_match_result,
                        "liveness": liveness_result
                    }
                )

                db.add(verification)

                # Update application biometric verification status
                application.biometric_verified = (
                    face_match_result.get('match', False) and
                    liveness_result.get('is_live', False)
                )

                db.commit()

                # Update completion percentage
                self._update_completion_percentage(application_id, db)

                return {
                    "success": True,
                    "face_match": face_match_result.get('match', False),
                    "face_match_confidence": face_match_result.get('confidence', 0.0),
                    "liveness_detected": liveness_result.get('is_live', False),
                    "liveness_confidence": liveness_result.get('confidence', 0.0),
                    "verification_timestamp": verification.created_at.isoformat()
                }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    async def assess_risk(self, application_id: str) -> Dict:
        """
        Perform comprehensive risk assessment
        """
        try:
            with self.db_session() as db:
                # Gather all application data
                application = db.query(KYCApplication).filter(
                    KYCApplication.id == application_id
                ).first()

                if not application:
                    return {"error": "Application not found"}

                documents = db.query(Document).filter(
                    Document.kyc_application_id == application_id
                ).all()

                verifications = db.query(Verification).filter(
                    Verification.kyc_application_id == application_id
                ).all()

                # Compile KYC data for risk assessment
                kyc_data = {
                    "document_data": self._compile_document_data(documents),
                    "biometric_data": self._compile_biometric_data(verifications),
                    "personal_data": {
                        "name": f"{application.first_name} {application.last_name}",
                        "date_of_birth": application.date_of_birth.isoformat() if application.date_of_birth else None,
                        "nationality": application.nationality,
                        "address": application.address,
                        "phone": None  # Would get from user record
                    },
                    "behavioral_data": {
                        "session_duration": 300,  # Placeholder - would track actual session time
                        "attempts": 1,  # Would track retry attempts
                        "mobile_device": True  # Would detect from user agent
                    }
                }

                # Perform compliance screening
                compliance_result = self.compliance_screening.screen_individual(
                    kyc_data["personal_data"]
                )

                # Add compliance data to kyc_data
                kyc_data["compliance_data"] = compliance_result

                # Perform risk assessment
                risk_result = self.risk_engine.assess_risk(kyc_data)

                return risk_result

        except Exception as e:
            return {
                "error": str(e),
                "overall_risk_score": 1.0,
                "risk_level": "critical",
                "recommendation": "manual_review"
            }

    def _compile_document_data(self, documents) -> Dict:
        """Compile document data for risk assessment"""
        if not documents:
            return {}

        # Get the best document scores
        quality_scores = [doc.quality_score for doc in documents if doc.quality_score]
        authenticity_scores = [doc.authenticity_score for doc in documents if doc.authenticity_score]

        document_data = {
            "quality_score": max(quality_scores) if quality_scores else 0.0,
            "authenticity_score": max(authenticity_scores) if authenticity_scores else 0.0,
            "face_found": any(
                doc.extracted_data and
                doc.extracted_data.get('face_data', {}).get('face_found', False)
                for doc in documents
            ),
            "extracted_text": " ".join([
                doc.extracted_data.get('extracted_text', '')
                for doc in documents
                if doc.extracted_data
            ])
        }

        return document_data

    def _compile_biometric_data(self, verifications) -> Dict:
        """Compile biometric verification data"""
        biometric_verifications = [
            v for v in verifications
            if v.verification_type == "biometric"
        ]

        if not biometric_verifications:
            return {}

        # Get the latest biometric verification
        latest_verification = max(biometric_verifications, key=lambda x: x.created_at)

        verification_data = latest_verification.verification_data or {}
        face_match_data = verification_data.get('face_match', {})
        liveness_data = verification_data.get('liveness', {})

        return {
            "face_match": face_match_data.get('match', False),
            "face_match_confidence": face_match_data.get('confidence', 0.0),
            "liveness_detected": liveness_data.get('is_live', False),
            "liveness_confidence": liveness_data.get('confidence', 0.0)
        }

    def _update_completion_percentage(self, application_id: str, db: Session):
        """Update application completion percentage"""
        application = db.query(KYCApplication).filter(
            KYCApplication.id == application_id
        ).first()

        if not application:
            return

        # Calculate completion based on completed steps
        steps_completed = 0
        total_steps = 5  # Personal info, document upload, document processing, biometric, risk assessment

        # Personal information (always completed if application exists)
        if application.first_name and application.last_name:
            steps_completed += 1

        # Document upload and processing
        documents = db.query(Document).filter(
            Document.kyc_application_id == application_id
        ).all()

        if documents:
            steps_completed += 1  # Document upload

            if any(doc.processing_status == "completed" for doc in documents):
                steps_completed += 1  # Document processing

        # Biometric verification
        if application.biometric_verified:
            steps_completed += 1

        # Risk assessment
        risk_assessments = db.query(RiskAssessment).filter(
            RiskAssessment.kyc_application_id == application_id
        ).all()

        if risk_assessments:
            steps_completed += 1

        # Update completion percentage
        completion_percentage = int((steps_completed / total_steps) * 100)
        application.completion_percentage = completion_percentage

        db.commit()

    def get_application_guidance(self, application_id: str) -> Dict:
        """
        Get real-time guidance for user on next steps
        """
        try:
            with self.db_session() as db:
                application = db.query(KYCApplication).filter(
                    KYCApplication.id == application_id
                ).first()

                if not application:
                    return {"error": "Application not found"}

                documents = db.query(Document).filter(
                    Document.kyc_application_id == application_id
                ).all()

                verifications = db.query(Verification).filter(
                    Verification.kyc_application_id == application_id
                ).all()

                guidance = {
                    "current_step": "unknown",
                    "next_steps": [],
                    "completion_percentage": application.completion_percentage,
                    "estimated_time_remaining": "Unknown"
                }

                # Determine current step and next actions
                if not documents:
                    guidance.update({
                        "current_step": "document_upload",
                        "next_steps": [
                            "Upload a government-issued ID (passport, driver's license, or national ID)",
                            "Ensure the document is clear and all text is readable",
                            "Make sure the document is not expired"
                        ],
                        "estimated_time_remaining": "2-3 minutes"
                    })
                elif any(doc.processing_status == "processing" for doc in documents):
                    guidance.update({
                        "current_step": "document_processing",
                        "next_steps": [
                            "Please wait while we process your documents",
                            "This usually takes 30-60 seconds"
                        ],
                        "estimated_time_remaining": "1 minute"
                    })
                elif not application.biometric_verified:
                    guidance.update({
                        "current_step": "biometric_verification",
                        "next_steps": [
                            "Take a clear selfie for identity verification",
                            "Make sure your face is well-lit and clearly visible",
                            "Look directly at the camera"
                        ],
                        "estimated_time_remaining": "1 minute"
                    })
                elif application.status == "pending":
                    guidance.update({
                        "current_step": "risk_assessment",
                        "next_steps": [
                            "Please wait while we complete the final verification",
                            "This process is automated and usually takes a few seconds"
                        ],
                        "estimated_time_remaining": "30 seconds"
                    })
                else:
                    guidance.update({
                        "current_step": "completed",
                        "next_steps": [
                            f"Your KYC application is {application.status}",
                            "You will receive an email notification with the results"
                        ],
                        "estimated_time_remaining": "Complete"
                    })

                return guidance

        except Exception as e:
            return {
                "error": str(e),
                "current_step": "error",
                "next_steps": ["Please contact support"],
                "estimated_time_remaining": "Unknown"
            }