import boto3

from app.core.config import AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_REGION, AWS_BUCKET_NAME

_s3_client = boto3.client(
    "s3",
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION,
)


def upload_file(s3_key: str, file_content: bytes) -> None:
    """Upload raw bytes to S3."""
    _s3_client.put_object(Bucket=AWS_BUCKET_NAME, Key=s3_key, Body=file_content)


def delete_file(s3_key: str) -> None:
    """Delete an object from S3."""
    _s3_client.delete_object(Bucket=AWS_BUCKET_NAME, Key=s3_key)
