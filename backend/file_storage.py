import os
import uuid
import aiofiles
from typing import Optional
from fastapi import UploadFile, HTTPException
import boto3
from botocore.exceptions import ClientError
from database import AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, S3_BUCKET_NAME

class FileStorage:
    """
    File storage service supporting both local and S3 storage
    """

    def __init__(self):
        self.use_s3 = bool(AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY)
        self.local_storage_path = "./uploads"

        # Ensure local storage directory exists
        os.makedirs(self.local_storage_path, exist_ok=True)

        # Initialize S3 client if credentials are available
        if self.use_s3:
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=AWS_ACCESS_KEY_ID,
                aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
                region_name=AWS_REGION
            )
        else:
            self.s3_client = None

    async def upload_file(
        self,
        file: UploadFile,
        application_id: str,
        document_type: str
    ) -> str:
        """
        Upload file to storage (S3 or local)
        """
        # Validate file
        self._validate_file(file)

        # Generate unique filename
        file_extension = os.path.splitext(file.filename)[1].lower()
        unique_filename = f"{application_id}_{document_type}_{uuid.uuid4()}{file_extension}"

        try:
            if self.use_s3:
                return await self._upload_to_s3(file, unique_filename)
            else:
                return await self._upload_locally(file, unique_filename)

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"File upload failed: {str(e)}")

    def _validate_file(self, file: UploadFile):
        """
        Validate uploaded file
        """
        # Check file size (max 10MB)
        max_size = 10 * 1024 * 1024  # 10MB
        if file.size and file.size > max_size:
            raise HTTPException(status_code=400, detail="File size too large (max 10MB)")

        # Check file type
        allowed_types = [
            'image/jpeg', 'image/jpg', 'image/png', 'image/gif',
            'application/pdf'
        ]
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=400,
                detail=f"File type not allowed. Allowed types: {', '.join(allowed_types)}"
            )

        # Check file extension
        allowed_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.pdf']
        file_extension = os.path.splitext(file.filename)[1].lower()
        if file_extension not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"File extension not allowed. Allowed extensions: {', '.join(allowed_extensions)}"
            )

    async def _upload_to_s3(self, file: UploadFile, filename: str) -> str:
        """
        Upload file to AWS S3
        """
        try:
            # Read file content
            file_content = await file.read()

            # Upload to S3
            self.s3_client.put_object(
                Bucket=S3_BUCKET_NAME,
                Key=f"kyc-documents/{filename}",
                Body=file_content,
                ContentType=file.content_type,
                ServerSideEncryption='AES256',  # Enable encryption
                Metadata={
                    'original-filename': file.filename,
                    'upload-timestamp': str(datetime.utcnow())
                }
            )

            # Return S3 URL
            return f"s3://{S3_BUCKET_NAME}/kyc-documents/{filename}"

        except ClientError as e:
            raise HTTPException(status_code=500, detail=f"S3 upload failed: {str(e)}")

    async def _upload_locally(self, file: UploadFile, filename: str) -> str:
        """
        Upload file to local storage
        """
        file_path = os.path.join(self.local_storage_path, filename)

        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            # Write file
            async with aiofiles.open(file_path, 'wb') as f:
                content = await file.read()
                await f.write(content)

            return file_path

        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Local upload failed: {str(e)}")

    async def download_file(self, file_path: str) -> bytes:
        """
        Download file from storage
        """
        try:
            if file_path.startswith('s3://'):
                return await self._download_from_s3(file_path)
            else:
                return await self._download_locally(file_path)

        except Exception as e:
            raise HTTPException(status_code=404, detail=f"File not found: {str(e)}")

    async def _download_from_s3(self, s3_path: str) -> bytes:
        """
        Download file from S3
        """
        # Parse S3 path
        path_parts = s3_path.replace('s3://', '').split('/', 1)
        bucket = path_parts[0]
        key = path_parts[1]

        try:
            response = self.s3_client.get_object(Bucket=bucket, Key=key)
            return response['Body'].read()

        except ClientError as e:
            raise HTTPException(status_code=404, detail=f"S3 download failed: {str(e)}")

    async def _download_locally(self, file_path: str) -> bytes:
        """
        Download file from local storage
        """
        if not os.path.exists(file_path):
            raise HTTPException(status_code=404, detail="File not found")

        async with aiofiles.open(file_path, 'rb') as f:
            return await f.read()

    def delete_file(self, file_path: str) -> bool:
        """
        Delete file from storage
        """
        try:
            if file_path.startswith('s3://'):
                return self._delete_from_s3(file_path)
            else:
                return self._delete_locally(file_path)

        except Exception as e:
            print(f"File deletion failed: {str(e)}")
            return False

    def _delete_from_s3(self, s3_path: str) -> bool:
        """
        Delete file from S3
        """
        # Parse S3 path
        path_parts = s3_path.replace('s3://', '').split('/', 1)
        bucket = path_parts[0]
        key = path_parts[1]

        try:
            self.s3_client.delete_object(Bucket=bucket, Key=key)
            return True

        except ClientError:
            return False

    def _delete_locally(self, file_path: str) -> bool:
        """
        Delete file from local storage
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
            return True

        except Exception:
            return False

    def get_file_url(self, file_path: str, expires_in: int = 3600) -> Optional[str]:
        """
        Generate signed URL for file access (S3 only)
        """
        if not file_path.startswith('s3://') or not self.s3_client:
            return None

        # Parse S3 path
        path_parts = file_path.replace('s3://', '').split('/', 1)
        bucket = path_parts[0]
        key = path_parts[1]

        try:
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': bucket, 'Key': key},
                ExpiresIn=expires_in
            )
            return url

        except ClientError:
            return None