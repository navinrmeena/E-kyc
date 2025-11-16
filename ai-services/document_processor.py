import cv2
import numpy as np
import pytesseract
from PIL import Image
import tensorflow as tf
from typing import Dict, List, Tuple, Optional
import re
import spacy
from datetime import datetime
import face_recognition
import json

class DocumentProcessor:
    """
    AI-powered document processing for KYC verification
    """

    def __init__(self, model_path: str = "./models/"):
        self.model_path = model_path
        self.nlp = spacy.load("en_core_web_sm")

        # Load pre-trained models
        self.document_classifier = self._load_document_classifier()
        self.quality_assessor = self._load_quality_assessor()

        # Document type patterns
        self.document_patterns = {
            'passport': {
                'keywords': ['passport', 'republic', 'nationality', 'sex', 'date of birth'],
                'fields': ['passport_number', 'name', 'nationality', 'date_of_birth', 'expiry_date']
            },
            'driver_license': {
                'keywords': ['driver', 'license', 'class', 'restrictions', 'endorsements'],
                'fields': ['license_number', 'name', 'address', 'date_of_birth', 'expiry_date']
            },
            'national_id': {
                'keywords': ['identity', 'citizen', 'national', 'id card'],
                'fields': ['id_number', 'name', 'address', 'date_of_birth', 'issue_date']
            }
        }

    def _load_document_classifier(self):
        """Load document classification model"""
        try:
            return tf.keras.models.load_model(f"{self.model_path}/document_classifier.h5")
        except:
            # Return dummy model for demo
            return None

    def _load_quality_assessor(self):
        """Load document quality assessment model"""
        try:
            return tf.keras.models.load_model(f"{self.model_path}/quality_assessor.h5")
        except:
            # Return dummy model for demo
            return None

    def process_document(self, image_path: str) -> Dict:
        """
        Main document processing pipeline
        """
        try:
            # Load and preprocess image
            image = cv2.imread(image_path)
            if image is None:
                raise ValueError("Could not load image")

            # Step 1: Document quality assessment
            quality_score = self._assess_quality(image)

            # Step 2: Document classification
            document_type = self._classify_document(image)

            # Step 3: OCR text extraction
            extracted_text = self._extract_text(image)

            # Step 4: Structured data extraction
            structured_data = self._extract_structured_data(extracted_text, document_type)

            # Step 5: Authenticity verification
            authenticity_score = self._verify_authenticity(image, document_type)

            # Step 6: Face extraction (if present)
            face_data = self._extract_face(image)

            return {
                'success': True,
                'document_type': document_type,
                'quality_score': quality_score,
                'authenticity_score': authenticity_score,
                'extracted_text': extracted_text,
                'structured_data': structured_data,
                'face_data': face_data,
                'processing_timestamp': datetime.utcnow().isoformat()
            }

        except Exception as e:
            return {
                'success': False,
                'error': str(e),
                'processing_timestamp': datetime.utcnow().isoformat()
            }

    def _assess_quality(self, image: np.ndarray) -> float:
        """
        Assess document image quality using multiple metrics
        """
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # 1. Blur detection using Laplacian variance
        blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()

        # 2. Brightness assessment
        brightness = np.mean(gray)
        brightness_score = 1.0 - abs(brightness - 127) / 127

        # 3. Contrast assessment
        contrast_score = gray.std() / 128.0

        # 4. Resolution check
        height, width = gray.shape
        resolution_score = min(width * height / (1920 * 1080), 1.0)

        # Combine scores (weighted average)
        quality_score = (
            0.3 * min(blur_score / 100, 1.0) +
            0.25 * brightness_score +
            0.25 * min(contrast_score, 1.0) +
            0.2 * resolution_score
        )

        return min(quality_score, 1.0)

    def _classify_document(self, image: np.ndarray) -> str:
        """
        Classify document type using computer vision
        """
        if self.document_classifier:
            # Preprocess image for model
            processed_image = cv2.resize(image, (224, 224))
            processed_image = processed_image.astype('float32') / 255.0
            processed_image = np.expand_dims(processed_image, axis=0)

            # Get prediction
            predictions = self.document_classifier.predict(processed_image)
            class_names = ['passport', 'driver_license', 'national_id', 'utility_bill']

            predicted_class = class_names[np.argmax(predictions)]
            confidence = np.max(predictions)

            if confidence > 0.7:
                return predicted_class

        # Fallback to text-based classification
        text = self._extract_text(image).lower()

        for doc_type, patterns in self.document_patterns.items():
            keyword_matches = sum(1 for keyword in patterns['keywords'] if keyword in text)
            if keyword_matches >= 2:
                return doc_type

        return 'unknown'

    def _extract_text(self, image: np.ndarray) -> str:
        """
        Extract text using OCR
        """
        # Preprocess image for better OCR
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Apply adaptive thresholding
        thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )

        # Noise removal
        kernel = np.ones((1, 1), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)

        # OCR configuration
        config = '--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz '

        try:
            text = pytesseract.image_to_string(thresh, config=config)
            return text.strip()
        except Exception as e:
            return f"OCR Error: {str(e)}"

    def _extract_structured_data(self, text: str, document_type: str) -> Dict:
        """
        Extract structured data based on document type
        """
        structured_data = {}

        if document_type not in self.document_patterns:
            return structured_data

        # Process text with spaCy for entity recognition
        doc = self.nlp(text)

        # Extract dates
        dates = []
        for ent in doc.ents:
            if ent.label_ == "DATE":
                dates.append(ent.text)

        # Extract specific patterns based on document type
        patterns = self.document_patterns[document_type]

        # Name extraction
        names = [ent.text for ent in doc.ents if ent.label_ == "PERSON"]
        if names:
            structured_data['name'] = names[0]

        # Document number extraction (varies by type)
        if document_type == 'passport':
            passport_pattern = r'[A-Z]{1,2}\d{7,9}'
            matches = re.findall(passport_pattern, text)
            if matches:
                structured_data['passport_number'] = matches[0]

        elif document_type == 'driver_license':
            license_pattern = r'[A-Z0-9]{8,12}'
            matches = re.findall(license_pattern, text)
            if matches:
                structured_data['license_number'] = matches[0]

        # Date extraction
        date_patterns = [
            r'\d{2}/\d{2}/\d{4}',
            r'\d{2}-\d{2}-\d{4}',
            r'\d{4}-\d{2}-\d{2}'
        ]

        for pattern in date_patterns:
            matches = re.findall(pattern, text)
            if matches:
                structured_data['dates_found'] = matches
                break

        return structured_data

    def _verify_authenticity(self, image: np.ndarray, document_type: str) -> float:
        """
        Verify document authenticity using multiple techniques
        """
        authenticity_score = 0.0

        # 1. Check for security features (watermarks, holograms)
        security_score = self._detect_security_features(image)

        # 2. Font consistency analysis
        font_score = self._analyze_font_consistency(image)

        # 3. Template matching (if templates available)
        template_score = self._template_matching(image, document_type)

        # 4. Tampering detection
        tampering_score = self._detect_tampering(image)

        # Combine scores
        authenticity_score = (
            0.3 * security_score +
            0.2 * font_score +
            0.3 * template_score +
            0.2 * tampering_score
        )

        return min(authenticity_score, 1.0)

    def _detect_security_features(self, image: np.ndarray) -> float:
        """
        Detect security features like watermarks
        """
        # Simplified implementation - in production, this would be more sophisticated
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Look for patterns that might indicate security features
        # This is a basic implementation
        edges = cv2.Canny(gray, 50, 150)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # Security features typically have specific geometric patterns
        security_patterns = 0
        for contour in contours:
            area = cv2.contourArea(contour)
            if 100 < area < 1000:  # Typical size for security elements
                security_patterns += 1

        return min(security_patterns / 10.0, 1.0)

    def _analyze_font_consistency(self, image: np.ndarray) -> float:
        """
        Analyze font consistency across the document
        """
        # Placeholder implementation
        # Real implementation would analyze character shapes and consistency
        return 0.8

    def _template_matching(self, image: np.ndarray, document_type: str) -> float:
        """
        Match against known document templates
        """
        # Placeholder - would compare against stored templates
        return 0.75

    def _detect_tampering(self, image: np.ndarray) -> float:
        """
        Detect signs of digital tampering
        """
        # Error Level Analysis (ELA) - simplified version
        # Real implementation would be more sophisticated
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Look for inconsistencies in compression artifacts
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        variance = laplacian.var()

        # Higher variance might indicate tampering
        tampering_score = max(0, 1.0 - (variance / 1000))

        return tampering_score

    def _extract_face(self, image: np.ndarray) -> Optional[Dict]:
        """
        Extract face from document if present
        """
        try:
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

            # Find face locations
            face_locations = face_recognition.face_locations(rgb_image)

            if face_locations:
                # Extract face encoding
                face_encodings = face_recognition.face_encodings(rgb_image, face_locations)

                if face_encodings:
                    # Get the first face
                    top, right, bottom, left = face_locations[0]
                    face_image = rgb_image[top:bottom, left:right]

                    return {
                        'face_found': True,
                        'face_location': {
                            'top': int(top),
                            'right': int(right),
                            'bottom': int(bottom),
                            'left': int(left)
                        },
                        'face_encoding': face_encodings[0].tolist(),
                        'quality_score': self._assess_face_quality(face_image)
                    }

            return {'face_found': False}

        except Exception as e:
            return {
                'face_found': False,
                'error': str(e)
            }

    def _assess_face_quality(self, face_image: np.ndarray) -> float:
        """
        Assess quality of extracted face
        """
        if face_image.size == 0:
            return 0.0

        # Convert to grayscale
        gray_face = cv2.cvtColor(face_image, cv2.COLOR_RGB2GRAY)

        # Check resolution
        height, width = gray_face.shape
        resolution_score = min((width * height) / (100 * 100), 1.0)

        # Check blur
        blur_score = min(cv2.Laplacian(gray_face, cv2.CV_64F).var() / 100, 1.0)

        # Check brightness
        brightness = np.mean(gray_face)
        brightness_score = 1.0 - abs(brightness - 127) / 127

        return (resolution_score + blur_score + brightness_score) / 3.0

class BiometricVerifier:
    """
    Biometric verification for face matching and liveness detection
    """

    def __init__(self):
        self.face_match_threshold = 0.6
        self.liveness_threshold = 0.7

    def verify_face_match(self, document_encoding: List[float], selfie_image_path: str) -> Dict:
        """
        Verify if face in document matches selfie
        """
        try:
            # Load selfie image
            selfie_image = face_recognition.load_image_file(selfie_image_path)

            # Find faces in selfie
            selfie_locations = face_recognition.face_locations(selfie_image)
            selfie_encodings = face_recognition.face_encodings(selfie_image, selfie_locations)

            if not selfie_encodings:
                return {
                    'match': False,
                    'confidence': 0.0,
                    'error': 'No face found in selfie'
                }

            # Compare with document face
            distances = face_recognition.face_distance([document_encoding], selfie_encodings[0])
            confidence = 1 - distances[0]

            is_match = confidence >= self.face_match_threshold

            return {
                'match': is_match,
                'confidence': float(confidence),
                'threshold': self.face_match_threshold
            }

        except Exception as e:
            return {
                'match': False,
                'confidence': 0.0,
                'error': str(e)
            }

    def detect_liveness(self, image_path: str) -> Dict:
        """
        Detect if the selfie is from a live person (anti-spoofing)
        """
        try:
            image = cv2.imread(image_path)

            # Simple liveness detection based on image analysis
            # In production, this would use specialized models

            # Check for signs of a screen/photo (moiré patterns, pixel uniformity)
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

            # Texture analysis
            texture_score = self._analyze_texture(gray)

            # Eye blink detection (placeholder)
            blink_score = 0.8  # Would be implemented with eye tracking

            # Overall liveness score
            liveness_score = (texture_score + blink_score) / 2.0

            return {
                'is_live': liveness_score >= self.liveness_threshold,
                'confidence': liveness_score,
                'threshold': self.liveness_threshold
            }

        except Exception as e:
            return {
                'is_live': False,
                'confidence': 0.0,
                'error': str(e)
            }

    def _analyze_texture(self, gray_image: np.ndarray) -> float:
        """
        Analyze image texture to detect spoofing attempts
        """
        # Local Binary Pattern analysis (simplified)
        # Real implementation would use more sophisticated texture analysis

        # Calculate standard deviation (texture measure)
        texture_std = np.std(gray_image)

        # Normalize to 0-1 range
        texture_score = min(texture_std / 50.0, 1.0)

        return texture_score