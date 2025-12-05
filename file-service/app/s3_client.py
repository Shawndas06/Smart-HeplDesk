import os
from minio import Minio
from minio.error import S3Error
import logging
from typing import Optional, BinaryIO
from datetime import timedelta

logger = logging.getLogger(__name__)

class S3Client:
    def __init__(self):
        self.endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
        self.access_key = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
        self.secret_key = os.getenv("MINIO_SECRET_KEY", "minioadmin")
        self.secure = False
        
        self.client = Minio(
            self.endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.secure
        )
        
        self.bucket_name = os.getenv("MINIO_BUCKET", "task-attachments")
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self):
        try:
            if not self.client.bucket_exists(self.bucket_name):
                self.client.make_bucket(self.bucket_name)
                logger.info(f"Created bucket: {self.bucket_name}")
        except S3Error as e:
            logger.error(f"Error creating bucket: {e}")

    def upload_file(self, object_key: str, file_data: BinaryIO, content_type: str, size: int) -> bool:
        try:
            self.client.put_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                data=file_data,
                length=size,
                content_type=content_type
            )
            logger.info(f"Uploaded file: {object_key}")
            return True
        except S3Error as e:
            logger.error(f"Error uploading file {object_key}: {e}")
            return False

    def download_file(self, object_key: str) -> Optional[bytes]:
        try:
            response = self.client.get_object(self.bucket_name, object_key)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            logger.error(f"Error downloading file {object_key}: {e}")
            return None

    def get_download_url(self, object_key: str, expires_in: int = 3600) -> Optional[str]:
        try:
            url = self.client.presigned_get_object(
                bucket_name=self.bucket_name,
                object_name=object_key,
                expires=timedelta(seconds=expires_in)
            )
            return url
        except S3Error as e:
            logger.error(f"Error generating download URL for {object_key}: {e}")
            return None

    def delete_file(self, object_key: str) -> bool:
        try:
            self.client.remove_object(self.bucket_name, object_key)
            logger.info(f"Deleted file: {object_key}")
            return True
        except S3Error as e:
            logger.error(f"Error deleting file {object_key}: {e}")
            return False

    def file_exists(self, object_key: str) -> bool:
        try:
            self.client.stat_object(self.bucket_name, object_key)
            return True
        except S3Error:
            return False

s3_client = S3Client()

