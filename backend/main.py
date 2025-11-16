from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import List, Optional
import uvicorn
import os
import uuid
from datetime import datetime
import json

from database import get_db, engine
from models import Base, User, KYCApplication, Document, Verification, RiskAssessment
from schemas import *
from auth import create_access_token, verify_token, get_current_user
from kyc_service import KYCService
from file_storage import FileStorage

# Create database tables
Base.metadata.create_all(bind=engine)

# Initialize FastAPI app
app = FastAPI(
    title="AI-Driven KYC API",
    description="Intelligent KYC verification system with AI-powered document processing",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

# Initialize services
kyc_service = KYCService()
file_storage = FileStorage()

# WebSocket connections for real-time updates
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.user_connections: dict = {}

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        self.active_connections.append(websocket)
        self.user_connections[user_id] = websocket

    def disconnect(self, websocket: WebSocket, user_id: str):
        self.active_connections.remove(websocket)
        if user_id in self.user_connections:
            del self.user_connections[user_id]

    async def send_personal_message(self, message: str, user_id: str):
        if user_id in self.user_connections:
            websocket = self.user_connections[user_id]
            await websocket.send_text(message)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await connection.send_text(message)

manager = ConnectionManager()

# Auth endpoints
@app.post("/auth/register", response_model=UserResponse)
async def register_user(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create new user
    user = User(
        id=str(uuid.uuid4()),
        email=user_data.email,
        phone=user_data.phone
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Create access token
    access_token = create_access_token(data={"sub": user.email, "user_id": user.id})

    return UserResponse(
        id=user.id,
        email=user.email,
        phone=user.phone,
        created_at=user.created_at,
        access_token=access_token
    )

@app.post("/auth/login", response_model=UserResponse)
async def login_user(login_data: UserLogin, db: Session = Depends(get_db)):
    """Login user"""
    user = db.query(User).filter(User.email == login_data.email).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(data={"sub": user.email, "user_id": user.id})

    return UserResponse(
        id=user.id,
        email=user.email,
        phone=user.phone,
        created_at=user.created_at,
        access_token=access_token
    )

# KYC Application endpoints
@app.post("/kyc/applications", response_model=KYCApplicationResponse)
async def create_kyc_application(
    application_data: KYCApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new KYC application"""
    # Check if user already has a pending/processing application
    existing_app = db.query(KYCApplication).filter(
        KYCApplication.user_id == current_user.id,
        KYCApplication.status.in_(["pending", "processing"])
    ).first()

    if existing_app:
        raise HTTPException(
            status_code=400,
            detail="User already has a pending KYC application"
        )

    # Create new application
    application = KYCApplication(
        id=str(uuid.uuid4()),
        user_id=current_user.id,
        first_name=application_data.first_name,
        last_name=application_data.last_name,
        date_of_birth=application_data.date_of_birth,
        nationality=application_data.nationality,
        address=application_data.address
    )

    db.add(application)
    db.commit()
    db.refresh(application)

    return KYCApplicationResponse.from_orm(application)

@app.get("/kyc/applications/{application_id}", response_model=KYCApplicationResponse)
async def get_kyc_application(
    application_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get KYC application details"""
    application = db.query(KYCApplication).filter(
        KYCApplication.id == application_id,
        KYCApplication.user_id == current_user.id
    ).first()

    if not application:
        raise HTTPException(status_code=404, detail="KYC application not found")

    return KYCApplicationResponse.from_orm(application)

@app.get("/kyc/applications", response_model=List[KYCApplicationResponse])
async def get_user_kyc_applications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all KYC applications for current user"""
    applications = db.query(KYCApplication).filter(
        KYCApplication.user_id == current_user.id
    ).order_by(KYCApplication.created_at.desc()).all()

    return [KYCApplicationResponse.from_orm(app) for app in applications]

# Document upload endpoints
@app.post("/kyc/applications/{application_id}/documents/upload")
async def upload_document(
    application_id: str,
    document_type: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload and process document"""
    # Verify application ownership
    application = db.query(KYCApplication).filter(
        KYCApplication.id == application_id,
        KYCApplication.user_id == current_user.id
    ).first()

    if not application:
        raise HTTPException(status_code=404, detail="KYC application not found")

    try:
        # Upload file to storage
        file_path = await file_storage.upload_file(file, application_id, document_type)

        # Create document record
        document = Document(
            id=str(uuid.uuid4()),
            kyc_application_id=application_id,
            document_type=document_type,
            file_path=file_path,
            file_size=file.size,
            mime_type=file.content_type,
            processing_status="processing"
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        # Process document asynchronously
        await kyc_service.process_document_async(document.id, file_path)

        # Send real-time update
        await manager.send_personal_message(
            json.dumps({
                "type": "document_uploaded",
                "application_id": application_id,
                "document_id": document.id,
                "status": "processing"
            }),
            current_user.id
        )

        return {
            "document_id": document.id,
            "status": "uploaded",
            "message": "Document uploaded successfully and processing started"
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@app.post("/kyc/applications/{application_id}/selfie/upload")
async def upload_selfie(
    application_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload selfie for biometric verification"""
    # Verify application ownership
    application = db.query(KYCApplication).filter(
        KYCApplication.id == application_id,
        KYCApplication.user_id == current_user.id
    ).first()

    if not application:
        raise HTTPException(status_code=404, detail="KYC application not found")

    try:
        # Upload selfie
        file_path = await file_storage.upload_file(file, application_id, "selfie")

        # Process biometric verification
        verification_result = await kyc_service.verify_biometric(application_id, file_path)

        # Send real-time update
        await manager.send_personal_message(
            json.dumps({
                "type": "biometric_processed",
                "application_id": application_id,
                "result": verification_result
            }),
            current_user.id
        )

        return verification_result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Selfie upload failed: {str(e)}")

# Risk assessment endpoint
@app.post("/kyc/applications/{application_id}/assess-risk")
async def assess_risk(
    application_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Perform comprehensive risk assessment"""
    application = db.query(KYCApplication).filter(
        KYCApplication.id == application_id,
        KYCApplication.user_id == current_user.id
    ).first()

    if not application:
        raise HTTPException(status_code=404, detail="KYC application not found")

    try:
        # Perform risk assessment
        risk_result = await kyc_service.assess_risk(application_id)

        # Save risk assessment
        risk_assessment = RiskAssessment(
            id=str(uuid.uuid4()),
            kyc_application_id=application_id,
            fraud_score=risk_result['component_scores']['fraud_score'],
            identity_score=risk_result['component_scores']['identity_risk'],
            document_score=risk_result['component_scores']['document_risk'],
            behavioral_score=risk_result['component_scores']['behavioral_risk'],
            overall_risk_score=risk_result['overall_risk_score'],
            risk_level=risk_result['risk_level'],
            model_version=risk_result['model_version'],
            features_used=risk_result.get('features_used', {})
        )

        db.add(risk_assessment)

        # Update application
        application.risk_score = risk_result['overall_risk_score']
        application.status = "processed" if risk_result['risk_level'] in ['low', 'medium'] else "manual_review"

        db.commit()

        # Send real-time update
        await manager.send_personal_message(
            json.dumps({
                "type": "risk_assessed",
                "application_id": application_id,
                "risk_level": risk_result['risk_level'],
                "status": application.status
            }),
            current_user.id
        )

        return risk_result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Risk assessment failed: {str(e)}")

# Real-time status endpoint
@app.get("/kyc/applications/{application_id}/status")
async def get_application_status(
    application_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get real-time application status"""
    application = db.query(KYCApplication).filter(
        KYCApplication.id == application_id,
        KYCApplication.user_id == current_user.id
    ).first()

    if not application:
        raise HTTPException(status_code=404, detail="KYC application not found")

    # Get related data
    documents = db.query(Document).filter(Document.kyc_application_id == application_id).all()
    verifications = db.query(Verification).filter(Verification.kyc_application_id == application_id).all()
    risk_assessments = db.query(RiskAssessment).filter(RiskAssessment.kyc_application_id == application_id).all()

    return {
        "application_id": application_id,
        "status": application.status,
        "completion_percentage": application.completion_percentage,
        "risk_score": application.risk_score,
        "documents": [
            {
                "id": doc.id,
                "type": doc.document_type,
                "status": doc.processing_status,
                "quality_score": doc.quality_score,
                "authenticity_score": doc.authenticity_score
            }
            for doc in documents
        ],
        "verifications": [
            {
                "id": ver.id,
                "type": ver.verification_type,
                "status": ver.status,
                "confidence_score": ver.confidence_score
            }
            for ver in verifications
        ],
        "risk_assessments": [
            {
                "id": risk.id,
                "overall_risk_score": risk.overall_risk_score,
                "risk_level": risk.risk_level,
                "created_at": risk.created_at
            }
            for risk in risk_assessments
        ]
    }

# WebSocket endpoint for real-time updates
@app.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    await manager.connect(websocket, user_id)
    try:
        while True:
            data = await websocket.receive_text()
            # Handle incoming messages if needed
            await manager.send_personal_message(f"Echo: {data}", user_id)
    except Exception as e:
        manager.disconnect(websocket, user_id)

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    }

# Admin endpoints (for demo purposes)
@app.get("/admin/applications", response_model=List[KYCApplicationResponse])
async def get_all_applications(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Get all KYC applications (admin only - for demo)"""
    applications = db.query(KYCApplication).offset(skip).limit(limit).all()
    return [KYCApplicationResponse.from_orm(app) for app in applications]

@app.put("/admin/applications/{application_id}/status")
async def update_application_status(
    application_id: str,
    status_update: dict,
    db: Session = Depends(get_db)
):
    """Update application status (admin only - for demo)"""
    application = db.query(KYCApplication).filter(
        KYCApplication.id == application_id
    ).first()

    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    application.status = status_update.get("status", application.status)
    if status_update.get("status") == "approved":
        application.approved_at = datetime.utcnow()

    db.commit()

    return {"message": "Status updated successfully"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)