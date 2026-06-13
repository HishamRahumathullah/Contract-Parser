import boto3
from botocore.config import Config
from typing import BinaryIO
import os
from app.core.config import settings

class StorageService:
    def __init__(self):
        self.s3 = boto3.client(
            's3',
            endpoint_url=settings.R2_ENDPOINT,
            aws_access_key_id=settings.R2_ACCESS_KEY_ID,
            aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
            config=Config(signature_version='s3v4')
        )
        self.bucket = settings.R2_BUCKET_NAME

    def upload_file(self, key: str, file: BinaryIO) -> str:
        self.s3.upload_fileobj(file, self.bucket, key)
        return key

    def get_presigned_url(self, key: str, expiration: int = 300) -> str:
        return self.s3.generate_presigned_url(
            'get_object',
            Params={'Bucket': self.bucket, 'Key': key},
            ExpiresIn=expiration
        )

    def delete_file(self, key: str):
        self.s3.delete_object(Bucket=self.bucket, Key=key)
