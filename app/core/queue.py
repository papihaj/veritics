"""
Task queue management for asynchronous job processing.

Uses RQ (Redis Queue) to distribute CPU-intensive tasks to background worker service.
Web API remains lightweight by offloading to dedicated worker process.
"""

import logging
import os
from typing import Any, Optional
from redis import Redis, ConnectionPool

logger = logging.getLogger(__name__)


def get_queue() -> Any:
    """
    Get or create the default RQ queue.
    
    Returns:
        RQ Queue connected to Redis
        
    Raises:
        ValueError: If REDIS_URL not configured
    """
    redis_url = os.getenv("REDIS_URL")
    
    if not redis_url:
        logger.error("REDIS_URL not set — cannot queue tasks. Ensure Upstash Redis is configured.")
        raise ValueError(
            "REDIS_URL environment variable not set. "
            "Set to your Upstash Redis URL: rediss://default:<password>@<host>:<port>"
        )

    # RQ imports unix fork-based scheduler modules on import in some versions.
    # On Windows local dev, fall back to FastAPI BackgroundTasks instead.
    if os.name == "nt":
        raise ValueError(
            "Redis queueing via RQ is not enabled on Windows in this environment. "
            "Use local BackgroundTasks fallback for development."
        )

    from rq import Queue
    
    try:
        pool = ConnectionPool.from_url(redis_url, decode_responses=True)
        conn = Redis(connection_pool=pool)
        conn.ping()
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}")
        raise ValueError(f"Cannot connect to Redis: {e}")
    
    # Return shared queue
    return Queue(
        name='default',
        connection=conn,
        default_result_ttl=500,
        job_monitoring_interval=30
    )


def enqueue_task(
    func,
    *args,
    job_id: Optional[str] = None,
    description: Optional[str] = None,
    **kwargs
) -> str:
    """
    Enqueue a task to the background worker.
    
    Args:
        func: Function to execute (should be importable by worker)
        *args: Positional arguments to pass to function
        job_id: Optional unique job ID (for deduplication/tracking)
        description: Optional human-readable description of the job
        **kwargs: Keyword arguments to pass to function
        
    Returns:
        Job ID string
        
    Raises:
        ValueError: If Redis is not available
    """
    try:
        queue = get_queue()
        
        # Enqueue the job
        job = queue.enqueue(
            func,
            *args,
            job_id=job_id,
            description=description,
            **kwargs
        )
        
        logger.info(f"✓ Enqueued {func.__module__}.{func.__name__} (job_id={job.id})")
        return job.id
        
    except ValueError as e:
        # Redis not available - cannot proceed
        logger.error(f"✗ Cannot enqueue task: {e}")
        raise
    except Exception as e:
        logger.error(f"✗ Failed to enqueue task: {e}")
        raise


def get_task_result(job_id: str) -> Optional[Any]:
    """
    Retrieve the result of a completed task.
    
    Args:
        job_id: The job ID returned from enqueue_task
        
    Returns:
        Task result if completed, None if still running or not found
    """
    try:
        queue = get_queue()
        job = queue.fetch_job(job_id)
        
        if job is None:
            return None
        
        if job.is_finished:
            return job.result
        elif job.is_failed:
            logger.warning(f"Job {job_id} failed: {job.exc_info}")
            return None
        else:
            return None  # Still running
            
    except Exception as e:
        logger.error(f"Error fetching job result {job_id}: {e}")
        return None
