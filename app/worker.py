"""
RQ Worker Service for Pharma Diligence Platform

This script runs in a separate Render background worker service.
It processes document extraction tasks queued to Redis.

Usage:
    python -m app.worker
    
This is CPU/memory intensive and should NOT run in the web service.
Render will restart this process if it dies, but it has dedicated memory allocation.
"""

import os
import sys
import logging
from redis import Redis, ConnectionPool
from rq import Worker, Queue
from rq.job import JobStatus
from rq.exceptions import InvalidJobOperation

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def get_redis_connection() -> Redis:
    """Get Redis connection from environment variables."""
    redis_url = os.getenv("REDIS_URL")
    
    if not redis_url:
        raise ValueError(
            "REDIS_URL environment variable not set. "
            "Set to your Upstash Redis URL: rediss://default:<password>@<host>:<port>"
        )
    
    logger.info(f"Connecting to Redis at {redis_url.split('@')[1] if '@' in redis_url else '...'}")
    
    try:
        # Use connection pool for better resource management
        pool = ConnectionPool.from_url(redis_url, decode_responses=True)
        conn = Redis(connection_pool=pool)
        conn.ping()
        logger.info("✓ Redis connection successful")
        return conn
    except Exception as e:
        logger.error(f"✗ Failed to connect to Redis: {e}")
        raise


def run_worker():
    """Start the worker service."""
    logger.info("=" * 60)
    logger.info("PHARMA DILIGENCE BACKGROUND WORKER SERVICE")
    logger.info("=" * 60)
    
    try:
        # Get Redis connection
        redis_conn = get_redis_connection()
        
        # Create queue(s)
        queue = Queue(
            name='default',
            connection=redis_conn,
            default_result_ttl=500,  # Keep results for 500 seconds
            job_monitoring_interval=30
        )
        
        logger.info(f"✓ Queue initialized: 'default'")
        logger.info(f"✓ Monitoring queued tasks...")
        logger.info("=" * 60)
        
        # Create worker
        worker = Worker(
            queues=[queue],
            connection=redis_conn,
            name='pharma-worker-1',
            default_result_ttl=500,
            job_monitoring_interval=30,
            exc_handler=handle_job_exception
        )
        
        logger.info("✓ Worker initialized: 'pharma-worker-1'")
        logger.info("✓ Ready to process tasks...")
        logger.info("=" * 60)
        
        # Start listening for jobs
        worker.work(with_scheduler=False, logging_level=logging.INFO)
        
    except KeyboardInterrupt:
        logger.info("\n✓ Worker shutting down gracefully...")
        sys.exit(0)
    except Exception as e:
        logger.critical(f"✗ Worker fatal error: {e}")
        sys.exit(1)


def handle_job_exception(job, connection, type_, value, traceback_):
    """
    Custom exception handler for failed jobs.
    Ensures database state is updated even if job crashes.
    """
    job_id = job.get_id()
    
    # Extract metadata from job
    job_name = job.func_name if hasattr(job, 'func_name') else 'unknown'
    job_args = job.args if hasattr(job, 'args') else ()
    
    logger.error(f"[Job {job_id}] FAILED: {job_name}({job_args})")
    logger.error(f"[Job {job_id}] Error: {type_.__name__}: {value}")
    
    # Attempt to mark file as failed in database
    try:
        if 'process_document_async' in job_name and len(job_args) >= 1:
            project_file_id = job_args[0]
            from app.services.project_service import ProjectService
            service = ProjectService()
            service.update_file_status(
                project_file_id,
                "failed",
                error_message=f"Worker error: {type_.__name__}: {str(value)[:200]}"
            )
            logger.info(f"[Job {job_id}] Updated ProjectFile {project_file_id} status to failed")
    except Exception as db_error:
        logger.error(f"[Job {job_id}] Could not update DB: {db_error}")
    
    # Return False to keep the failed job in Redis for inspection
    return False


if __name__ == '__main__':
    run_worker()
