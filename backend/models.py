from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, Float, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    # Relationships
    kyc_applications = relationship("KYCApplication", back_populates="user")

class KYCApplication(Base):
    __tablename__ = "kyc_applications"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    status = Column(String, nullable=False, default="pending")  # pending, processing, approved, rejected, manual_review
    risk_score = Column(Float, nullable=True)
    confidence_score = Column(Float, nullable=True)
    completion_percentage = Column(Integer, default=0)

    # Personal Information
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    date_of_birth = Column(DateTime, nullable=True)
    nationality = Column(String, nullable=True)
    address = Column(Text, nullable=True)

    # Verification flags
    document_verified = Column(Boolean, default=False)
    biometric_verified = Column(Boolean, default=False)
    address_verified = Column(Boolean, default=False)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    approved_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="kyc_applications")
    documents = relationship("Document", back_populates="kyc_application")
    verifications = relationship("Verification", back_populates="kyc_application")
    risk_assessments = relationship("RiskAssessment", back_populates="kyc_application")

class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    kyc_application_id = Column(String, ForeignKey("kyc_applications.id"), nullable=False)
    document_type = Column(String, nullable=False)  # passport, driver_license, national_id, utility_bill
    file_path = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String, nullable=False)

    # AI Processing Results
    extracted_data = Column(JSON, nullable=True)
    quality_score = Column(Float, nullable=True)
    authenticity_score = Column(Float, nullable=True)
    processing_status = Column(String, default="pending")  # pending, processing, completed, failed

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    kyc_application = relationship("KYCApplication", back_populates="documents")

class Verification(Base):
    __tablename__ = "verifications"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    kyc_application_id = Column(String, ForeignKey("kyc_applications.id"), nullable=False)
    verification_type = Column(String, nullable=False)  # document, biometric, address, phone, email
    status = Column(String, nullable=False)  # pending, verified, failed
    confidence_score = Column(Float, nullable=True)

    # Verification details
    verification_data = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    kyc_application = relationship("KYCApplication", back_populates="verifications")

class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    kyc_application_id = Column(String, ForeignKey("kyc_applications.id"), nullable=False)

    # Risk factors
    fraud_score = Column(Float, nullable=False, default=0.0)
    identity_score = Column(Float, nullable=False, default=0.0)
    document_score = Column(Float, nullable=False, default=0.0)
    behavioral_score = Column(Float, nullable=False, default=0.0)

    # Overall assessment
    overall_risk_score = Column(Float, nullable=False, default=0.0)
    risk_level = Column(String, nullable=False)  # low, medium, high, critical

    # ML Model details
    model_version = Column(String, nullable=False)
    features_used = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    kyc_application = relationship("KYCApplication", back_populates="risk_assessments")

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, nullable=True)
    kyc_application_id = Column(String, nullable=True)
    action = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=False)

    # Change details
    old_values = Column(JSON, nullable=True)
    new_values = Column(JSON, nullable=True)
    ip_address = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

class ComplianceCheck(Base):
    __tablename__ = "compliance_checks"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    kyc_application_id = Column(String, ForeignKey("kyc_applications.id"), nullable=False)

    # Compliance types
    aml_check = Column(Boolean, default=False)
    sanctions_check = Column(Boolean, default=False)
    pep_check = Column(Boolean, default=False)  # Politically Exposed Person

    # Results
    aml_result = Column(String, nullable=True)  # clear, match, potential_match
    sanctions_result = Column(String, nullable=True)
    pep_result = Column(String, nullable=True)

    # Details
    match_details = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)