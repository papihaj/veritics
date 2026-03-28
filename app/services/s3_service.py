from typing import Any

import boto3

from app.core.config import AWS_ACCESS_KEY_ID, AWS_BUCKET_NAME, AWS_REGION, AWS_SECRET_ACCESS_KEY

_s3_client = boto3.client(
    "s3",
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION,
)


def upload_file(s3_key: str, file_content: bytes) -> None:
    """Upload raw bytes to S3."""
    _s3_client.put_object(Bucket=AWS_BUCKET_NAME, Key=s3_key, Body=file_content)


def upload_fileobj(s3_key: str, file_obj: Any, content_type: str | None = None) -> None:
    """Upload a file-like object to S3 without buffering full content in memory."""
    extra_args = {"ContentType": content_type} if content_type else None
    _s3_client.upload_fileobj(file_obj, AWS_BUCKET_NAME, s3_key, ExtraArgs=extra_args or {})


def delete_file(s3_key: str) -> None:
    """Delete an object from S3."""
    _s3_client.delete_object(Bucket=AWS_BUCKET_NAME, Key=s3_key)


def generate_signed_url(s3_key: str, expiration: int = 3600) -> str:
    """
    Generate a pre-signed URL to access an S3 object.

    Args:
        s3_key: The S3 object key
        expiration: URL expiration time in seconds (default 1 hour)

    Returns:
        Pre-signed URL string
    """
    url = _s3_client.generate_presigned_url(
        "get_object",
        Params={"Bucket": AWS_BUCKET_NAME, "Key": s3_key},
        ExpiresIn=expiration,
    )
    return url


def get_object_stream(s3_key: str) -> tuple[Any, str | None, int | None]:
    """
    Stream an object from S3.

    Returns:
        (body_stream, content_type, content_length)
    """
    response = _s3_client.get_object(Bucket=AWS_BUCKET_NAME, Key=s3_key)
    body = response["Body"]
    content_type = response.get("ContentType")
    content_length = response.get("ContentLength")
    return body, content_type, content_length
