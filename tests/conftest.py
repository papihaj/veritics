"""Pytest configuration and fixtures."""

import os
import sys
from unittest.mock import MagicMock, patch

# Set mock env vars before any imports
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = "test-key"
os.environ["AWS_ACCESS_KEY_ID"] = "test-key"
os.environ["AWS_SECRET_ACCESS_KEY"] = "test-secret"
os.environ["AWS_REGION"] = "us-east-1"
os.environ["AWS_BUCKET_NAME"] = "test-bucket"
os.environ["HUGGINGFACE_API_TOKEN"] = "test-token"

# Mock external modules before they're imported
sys.modules["supabase"] = MagicMock()
sys.modules["boto3"] = MagicMock()
sys.modules["huggingface_hub"] = MagicMock()
