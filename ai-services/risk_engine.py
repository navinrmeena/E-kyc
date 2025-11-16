import numpy as np
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import xgboost as xgb
import joblib
from sklearn.preprocessing import StandardScaler
import requests
import json

class RiskAssessmentEngine:
    """
    AI-powered risk assessment engine for KYC applications
    """

    def __init__(self, model_path: str = "./models/"):
        self.model_path = model_path
        self.fraud_model = self._load_fraud_model()
        self.scaler = self._load_scaler()

        # Risk thresholds
        self.risk_thresholds = {
            'low': 0.3,
            'medium': 0.6,
            'high': 0.8,
            'critical': 1.0
        }

        # Feature weights
        self.feature_weights = {
            'document_quality': 0.2,
            'biometric_confidence': 0.25,
            'data_consistency': 0.2,
            'behavioral_factors': 0.15,
            'external_checks': 0.2
        }

    def _load_fraud_model(self):
        """Load pre-trained fraud detection model"""
        try:
            return joblib.load(f"{self.model_path}/fraud_model.pkl")
        except:
            # Return XGBoost model with dummy parameters for demo
            return xgb.XGBClassifier(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42
            )

    def _load_scaler(self):
        """Load feature scaler"""
        try:
            return joblib.load(f"{self.model_path}/feature_scaler.pkl")
        except:
            return StandardScaler()

    def assess_risk(self, kyc_data: Dict) -> Dict:
        """
        Comprehensive risk assessment for KYC application
        """
        try:
            # Extract features from KYC data
            features = self._extract_features(kyc_data)

            # Calculate individual risk scores
            document_risk = self._assess_document_risk(kyc_data.get('document_data', {}))
            biometric_risk = self._assess_biometric_risk(kyc_data.get('biometric_data', {}))
            identity_risk = self._assess_identity_risk(kyc_data.get('personal_data', {}))
            behavioral_risk = self._assess_behavioral_risk(kyc_data.get('behavioral_data', {}))
            compliance_risk = self._assess_compliance_risk(kyc_data.get('personal_data', {}))

            # ML-based fraud prediction
            fraud_score = self._predict_fraud(features)

            # Calculate overall risk score
            overall_risk = self._calculate_overall_risk({
                'document_risk': document_risk,
                'biometric_risk': biometric_risk,
                'identity_risk': identity_risk,
                'behavioral_risk': behavioral_risk,
                'compliance_risk': compliance_risk,
                'fraud_score': fraud_score
            })

            # Determine risk level
            risk_level = self._determine_risk_level(overall_risk)

            # Generate risk explanation
            risk_factors = self._identify_risk_factors({
                'document_risk': document_risk,
                'biometric_risk': biometric_risk,
                'identity_risk': identity_risk,
                'behavioral_risk': behavioral_risk,
                'compliance_risk': compliance_risk,
                'fraud_score': fraud_score
            })

            return {
                'overall_risk_score': overall_risk,
                'risk_level': risk_level,
                'component_scores': {
                    'document_risk': document_risk,
                    'biometric_risk': biometric_risk,
                    'identity_risk': identity_risk,
                    'behavioral_risk': behavioral_risk,
                    'compliance_risk': compliance_risk,
                    'fraud_score': fraud_score
                },
                'risk_factors': risk_factors,
                'recommendation': self._get_recommendation(risk_level),
                'assessment_timestamp': datetime.utcnow().isoformat(),
                'model_version': '1.0'
            }

        except Exception as e:
            return {
                'error': str(e),
                'overall_risk_score': 1.0,  # Maximum risk on error
                'risk_level': 'critical',
                'recommendation': 'manual_review'
            }

    def _extract_features(self, kyc_data: Dict) -> np.ndarray:
        """
        Extract numerical features for ML model
        """
        features = []

        # Document features
        doc_data = kyc_data.get('document_data', {})
        features.extend([
            doc_data.get('quality_score', 0.0),
            doc_data.get('authenticity_score', 0.0),
            1.0 if doc_data.get('face_found', False) else 0.0,
            len(doc_data.get('extracted_text', '')) / 1000.0  # Text length normalized
        ])

        # Biometric features
        bio_data = kyc_data.get('biometric_data', {})
        features.extend([
            bio_data.get('face_match_confidence', 0.0),
            bio_data.get('liveness_confidence', 0.0),
            1.0 if bio_data.get('face_match', False) else 0.0
        ])

        # Personal data consistency features
        personal_data = kyc_data.get('personal_data', {})
        features.extend([
            1.0 if personal_data.get('name') else 0.0,
            1.0 if personal_data.get('date_of_birth') else 0.0,
            1.0 if personal_data.get('address') else 0.0,
            len(personal_data.get('phone', '')) / 15.0  # Phone length normalized
        ])

        # Behavioral features
        behavioral_data = kyc_data.get('behavioral_data', {})
        features.extend([
            behavioral_data.get('session_duration', 0) / 3600.0,  # Hours
            behavioral_data.get('attempts', 1),
            1.0 if behavioral_data.get('mobile_device', False) else 0.0
        ])

        # Pad or truncate to fixed size (e.g., 20 features)
        target_length = 20
        features = features[:target_length]
        features.extend([0.0] * (target_length - len(features)))

        return np.array(features).reshape(1, -1)

    def _assess_document_risk(self, document_data: Dict) -> float:
        """
        Assess risk based on document analysis
        """
        if not document_data:
            return 1.0

        risk_factors = []

        # Quality score (inverted - low quality = high risk)
        quality_score = document_data.get('quality_score', 0.0)
        quality_risk = 1.0 - quality_score
        risk_factors.append(quality_risk * 0.4)

        # Authenticity score (inverted)
        auth_score = document_data.get('authenticity_score', 0.0)
        auth_risk = 1.0 - auth_score
        risk_factors.append(auth_risk * 0.4)

        # Missing face in ID document
        if not document_data.get('face_found', False):
            risk_factors.append(0.2)

        return min(sum(risk_factors), 1.0)

    def _assess_biometric_risk(self, biometric_data: Dict) -> float:
        """
        Assess risk based on biometric verification
        """
        if not biometric_data:
            return 1.0

        risk_factors = []

        # Face match confidence (inverted)
        face_confidence = biometric_data.get('face_match_confidence', 0.0)
        face_risk = 1.0 - face_confidence
        risk_factors.append(face_risk * 0.5)

        # Liveness detection (inverted)
        liveness_confidence = biometric_data.get('liveness_confidence', 0.0)
        liveness_risk = 1.0 - liveness_confidence
        risk_factors.append(liveness_risk * 0.3)

        # Face match result
        if not biometric_data.get('face_match', False):
            risk_factors.append(0.2)

        return min(sum(risk_factors), 1.0)

    def _assess_identity_risk(self, personal_data: Dict) -> float:
        """
        Assess risk based on identity data consistency and completeness
        """
        if not personal_data:
            return 1.0

        risk_factors = []

        # Missing critical fields
        required_fields = ['name', 'date_of_birth', 'address']
        missing_fields = sum(1 for field in required_fields if not personal_data.get(field))
        risk_factors.append((missing_fields / len(required_fields)) * 0.4)

        # Age validation
        dob = personal_data.get('date_of_birth')
        if dob:
            try:
                if isinstance(dob, str):
                    birth_date = datetime.fromisoformat(dob.replace('Z', '+00:00'))
                else:
                    birth_date = dob

                age = (datetime.now() - birth_date).days / 365.25

                # Risk increases for very young or very old ages
                if age < 18 or age > 100:
                    risk_factors.append(0.3)
                elif age < 21:  # Young adults have higher risk
                    risk_factors.append(0.1)

            except:
                risk_factors.append(0.2)  # Invalid date format

        # Phone number validation
        phone = personal_data.get('phone', '')
        if phone and len(phone) < 10:
            risk_factors.append(0.1)

        return min(sum(risk_factors), 1.0)

    def _assess_behavioral_risk(self, behavioral_data: Dict) -> float:
        """
        Assess risk based on user behavior patterns
        """
        if not behavioral_data:
            return 0.3  # Moderate risk for missing behavioral data

        risk_factors = []

        # Session duration (too fast might indicate automation)
        session_duration = behavioral_data.get('session_duration', 0)
        if session_duration < 60:  # Less than 1 minute
            risk_factors.append(0.3)
        elif session_duration < 120:  # Less than 2 minutes
            risk_factors.append(0.1)

        # Multiple attempts
        attempts = behavioral_data.get('attempts', 1)
        if attempts > 3:
            risk_factors.append(0.2)
        elif attempts > 1:
            risk_factors.append(0.1)

        # Time of day (unusual hours might be suspicious)
        current_hour = datetime.now().hour
        if current_hour < 6 or current_hour > 23:
            risk_factors.append(0.1)

        return min(sum(risk_factors), 1.0)

    def _assess_compliance_risk(self, personal_data: Dict) -> float:
        """
        Assess compliance-related risks (sanctions, PEP, etc.)
        """
        # In a real implementation, this would check against:
        # - OFAC sanctions lists
        # - PEP databases
        # - Adverse media screening
        # - Country risk ratings

        risk_factors = []

        # Placeholder implementation
        nationality = personal_data.get('nationality', '').lower()

        # High-risk countries (example list)
        high_risk_countries = ['unknown', 'afghanistan', 'iran', 'north korea']
        if nationality in high_risk_countries:
            risk_factors.append(0.5)

        # Name screening (placeholder)
        name = personal_data.get('name', '').lower()
        if any(suspicious in name for suspicious in ['test', 'fake', 'sample']):
            risk_factors.append(0.3)

        return min(sum(risk_factors), 1.0)

    def _predict_fraud(self, features: np.ndarray) -> float:
        """
        Use ML model to predict fraud probability
        """
        try:
            # Scale features
            if hasattr(self.scaler, 'transform'):
                features_scaled = self.scaler.transform(features)
            else:
                features_scaled = features

            # Get fraud probability
            if hasattr(self.fraud_model, 'predict_proba'):
                fraud_prob = self.fraud_model.predict_proba(features_scaled)[0][1]
            else:
                # Dummy prediction for demo
                fraud_prob = np.mean(features_scaled) * 0.5

            return min(max(fraud_prob, 0.0), 1.0)

        except Exception as e:
            # Fallback to feature-based scoring
            return min(np.mean(features) * 0.8, 1.0)

    def _calculate_overall_risk(self, component_scores: Dict) -> float:
        """
        Calculate weighted overall risk score
        """
        weighted_score = (
            component_scores['document_risk'] * 0.25 +
            component_scores['biometric_risk'] * 0.25 +
            component_scores['identity_risk'] * 0.2 +
            component_scores['behavioral_risk'] * 0.1 +
            component_scores['compliance_risk'] * 0.1 +
            component_scores['fraud_score'] * 0.1
        )

        return min(weighted_score, 1.0)

    def _determine_risk_level(self, risk_score: float) -> str:
        """
        Determine risk level based on score
        """
        if risk_score <= self.risk_thresholds['low']:
            return 'low'
        elif risk_score <= self.risk_thresholds['medium']:
            return 'medium'
        elif risk_score <= self.risk_thresholds['high']:
            return 'high'
        else:
            return 'critical'

    def _identify_risk_factors(self, component_scores: Dict) -> List[str]:
        """
        Identify specific risk factors based on component scores
        """
        risk_factors = []

        threshold = 0.5  # Risk factors above this threshold are flagged

        if component_scores['document_risk'] > threshold:
            risk_factors.append("Document quality or authenticity concerns")

        if component_scores['biometric_risk'] > threshold:
            risk_factors.append("Biometric verification issues")

        if component_scores['identity_risk'] > threshold:
            risk_factors.append("Identity data inconsistencies")

        if component_scores['behavioral_risk'] > threshold:
            risk_factors.append("Suspicious behavioral patterns")

        if component_scores['compliance_risk'] > threshold:
            risk_factors.append("Compliance screening alerts")

        if component_scores['fraud_score'] > threshold:
            risk_factors.append("High fraud probability indicators")

        return risk_factors

    def _get_recommendation(self, risk_level: str) -> str:
        """
        Get processing recommendation based on risk level
        """
        recommendations = {
            'low': 'auto_approve',
            'medium': 'enhanced_verification',
            'high': 'manual_review',
            'critical': 'reject'
        }

        return recommendations.get(risk_level, 'manual_review')

class ComplianceScreening:
    """
    Compliance screening for sanctions, PEP, and adverse media
    """

    def __init__(self):
        self.sanctions_lists = self._load_sanctions_lists()
        self.pep_database = self._load_pep_database()

    def _load_sanctions_lists(self):
        """Load sanctions lists (OFAC, UN, EU, etc.)"""
        # In production, this would load from official sources
        return {
            'ofac': ['sample_sanctioned_entity'],  # Placeholder
            'un': [],
            'eu': []
        }

    def _load_pep_database(self):
        """Load Politically Exposed Persons database"""
        # In production, this would be a comprehensive PEP database
        return ['sample_pep_name']  # Placeholder

    def screen_individual(self, personal_data: Dict) -> Dict:
        """
        Screen individual against compliance databases
        """
        results = {
            'sanctions_match': False,
            'pep_match': False,
            'adverse_media_match': False,
            'risk_score': 0.0,
            'matches': []
        }

        name = personal_data.get('name', '').lower()

        # Sanctions screening
        for list_name, entities in self.sanctions_lists.items():
            for entity in entities:
                if self._fuzzy_match(name, entity.lower()):
                    results['sanctions_match'] = True
                    results['matches'].append({
                        'type': 'sanctions',
                        'list': list_name,
                        'entity': entity,
                        'confidence': 0.8
                    })

        # PEP screening
        for pep_name in self.pep_database:
            if self._fuzzy_match(name, pep_name.lower()):
                results['pep_match'] = True
                results['matches'].append({
                    'type': 'pep',
                    'entity': pep_name,
                    'confidence': 0.7
                })

        # Calculate risk score
        if results['sanctions_match']:
            results['risk_score'] += 0.8
        if results['pep_match']:
            results['risk_score'] += 0.6
        if results['adverse_media_match']:
            results['risk_score'] += 0.4

        results['risk_score'] = min(results['risk_score'], 1.0)

        return results

    def _fuzzy_match(self, name1: str, name2: str, threshold: float = 0.8) -> bool:
        """
        Fuzzy string matching for name comparison
        """
        # Simple implementation - in production, would use more sophisticated
        # algorithms like Levenshtein distance, Jaro-Winkler, etc.

        # Remove common prefixes/suffixes
        name1_clean = name1.replace('mr.', '').replace('mrs.', '').replace('dr.', '').strip()
        name2_clean = name2.replace('mr.', '').replace('mrs.', '').replace('dr.', '').strip()

        # Simple similarity check
        if name1_clean == name2_clean:
            return True

        # Check if one name contains the other
        if name1_clean in name2_clean or name2_clean in name1_clean:
            return len(max(name1_clean, name2_clean, key=len)) / len(min(name1_clean, name2_clean, key=len)) <= 1.5

        return False