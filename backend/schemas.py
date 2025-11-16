from pydantic import BaseModel, EmailStr
from typing import Optional, List, Dict, Any
from datetime import datetime

# User schemas
class UserCreate(BaseModel):
    email: EmailStr
    phone: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr

class UserResponse(BaseModel):
    id: str
    email: str
    phone: Optional[str]
    created_at: datetime
    access_token: Optional[str] = None

    class Config:
        from_attributes = True

# KYC Application schemas
class KYCApplicationCreate(BaseModel):
    first_name: str
    last_name: str
    date_of_birth: datetime
    nationality: str
    address: str

class KYCApplicationResponse(BaseModel):
    id: str
    user_id: str
    status: str
    risk_score: Optional[float]
    confidence_score: Optional[float]
    completion_percentage: int
    first_name: Optional[str]
    last_name: Optional[str]
    date_of_birth: Optional[datetime]
    nationality: Optional[str]
    address: Optional[str]
    document_verified: bool
    biometric_verified: bool
    address_verified: bool
    created_at: datetime
    updated_at: datetime
    approved_at: Optional[datetime]

    class Config:
        from_attributes = True

# Document schemas
class DocumentResponse(BaseModel):
    id: str
    kyc_application_id: str
    document_type: str
    file_path: str
    file_size: int
    mime_type: str
    extracted_data: Optional[Dict[str, Any]]
    quality_score: Optional[float]
    authenticity_score: Optional[float]
    processing_status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Verification schemas
class VerificationResponse(BaseModel):
    id: str
    kyc_application_id: str
    verification_type: str
    status: str
    confidence_score: Optional[float]
    verification_data: Optional[Dict[str, Any]]
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Risk Assessment schemas
class RiskAssessmentResponse(BaseModel):
    id: str
    kyc_application_id: str
    fraud_score: float
    identity_score: float
    document_score: float
    behavioral_score: float
    overall_risk_score: float
    risk_level: str
    model_version: str
    features_used: Optional[Dict[str, Any]]
    created_at: datetime

    class Config:
        from_attributes = True

# Real-time update schemas
class StatusUpdate(BaseModel):
    type: str
    application_id: str
    status: str
    data: Optional[Dict[str, Any]] = None
    timestamp: datetime = datetime.utcnow()

# Document processing result schemas
class DocumentProcessingResult(BaseModel):
    success: bool
    document_type: Optional[str] = None
    quality_score: Optional[float] = None
    authenticity_score: Optional[float] = None
    extracted_text: Optional[str] = None
    structured_data: Optional[Dict[str, Any]] = None
    face_data: Optional[Dict[str, Any]] = None
    processing_timestamp: Optional[str] = None
    error: Optional[str] = None

# Biometric verification schemas
class BiometricVerificationResult(BaseModel):
    face_match: bool
    face_match_confidence: float
    liveness_detected: bool
    liveness_confidence: float
    verification_timestamp: str
    error: Optional[str] = None

# Risk assessment schemas
class RiskAssessmentResult(BaseModel):
    overall_risk_score: float
    risk_level: str
    component_scores: Dict[str, float]
    risk_factors: List[str]
    recommendation: str
    assessment_timestamp: str
    model_version: str

# Compliance screening schemas
class ComplianceScreeningResult(BaseModel):
    sanctions_match: bool
    pep_match: bool
    adverse_media_match: bool
    risk_score: float
    matches: List[Dict[str, Any]]

# File upload schemas
class FileUploadResponse(BaseModel):
    document_id: str
    status: str
    message: str