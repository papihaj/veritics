"""
RQ-based task queue for document processing.

This module defines tasks that are enqueued to Redis and processed by a separate worker service.
Keeps the web API lightweight by offloading CPU-intensive work.
"""

import logging
from typing import Optional

logger = logging.getLogger(__name__)


def process_document_async(project_file_id: int, project_id: int, s3_key: str) -> str:
    """
    Enqueued task: Process uploaded document through extraction pipeline.
    
    Called from API endpoint → task queued to Redis → worker picks up and runs.
    Worker has separate memory space and can handle large transformations.
    
    Args:
        project_file_id: Database ID of ProjectFile record
        project_id: Database ID of Project record
        s3_key: S3 object key (path) for the uploaded file
        
    Returns:
        Task ID or status message
    """
    from app.services.project_service import ProjectService
    
    db_service = ProjectService()
    
    try:
        # Mark file as processing immediately upon task pickup
        project_file = db_service.get_file(project_file_id)
        if project_file and project_file.status == "pending":
            db_service.update_file_status(project_file_id, "processing", error_message=None)
            logger.info(f"[Task {project_file_id}] Marked file as processing, starting extraction")
        
        # Import heavy pipeline only when task actually runs (in worker process)
        from app.extraction.pipeline import process_document_async as _process_document_async
        
        result = _process_document_async(project_file_id, project_id)
        
        logger.info(f"[Task {project_file_id}] Extraction completed successfully")
        return result
        
    except Exception as e:
        logger.exception(f"[Task {project_file_id}] Extraction failed: {str(e)}")
        db_service.update_file_status(
            project_file_id,
            "failed",
            error_message=f"Processing error: {str(e)[:200]}"
        )
        raise


def process_insights_async(project_file_id: int, project_id: int) -> dict:
    """
    Enqueued task: Run LLM-based insight extraction for a file after user tagging.
    
    Args:
        project_file_id: File ID to analyze
        project_id: Project ID context
        
    Returns:
        Dictionary of extraction results
    """
    try:
        logger.info(f"[Task insights:file_{project_file_id}:project_{project_id}] Starting insights extraction")
        
        # Import processor only when task actually runs
        from app.extraction.pipeline import process_insights_async as _process_insights_async
        
        result = _process_insights_async(project_file_id, project_id)
        logger.info(f"[Task insights:file_{project_file_id}:project_{project_id}] Extraction completed")
        return result
    except Exception as e:
        logger.exception(f"[Task insights:file_{project_file_id}:project_{project_id}] Failed: {str(e)}")
        raise


def extract_insights_async(
    project_id: int,
    category: str,
    chunk_limit: Optional[int] = None
) -> dict:
    """
    Enqueued task: Run LLM-based insight extraction for a project category.
    
    Args:
        project_id: Project ID to analyze
        category: Insight category (clinical, regulatory, manufacturing, ip, commercial, strategic, risk, molecule)
        chunk_limit: Optional limit on chunks to use
        
    Returns:
        Dictionary of extracted insights
    """
    from app.services.rag_service import RAGService
    
    service = RAGService()
    
    try:
        logger.info(f"[Task extraction:{category}:project_{project_id}] Starting extraction")
        result = service.extract_insights(project_id, category, chunk_limit)
        logger.info(f"[Task extraction:{category}:project_{project_id}] Extraction completed")
        return result
    except Exception as e:
        logger.exception(f"[Task extraction:{category}:project_{project_id}] Failed: {str(e)}")
        raise


def extract_key_findings_async(project_id: int) -> list:
    """
    Enqueued task: Extract and store key findings from processed documents.
    
    Args:
        project_id: Project ID to analyze
        
    Returns:
        List of extracted key findings
    """
    from app.services.rag_service import RAGService
    
    service = RAGService()
    
    try:
        logger.info(f"[Task key_findings:project_{project_id}] Starting extraction")
        result = service.extract_key_findings(project_id)
        logger.info(f"[Task key_findings:project_{project_id}] Extraction completed")
        return result
    except Exception as e:
        logger.exception(f"[Task key_findings:project_{project_id}] Failed: {str(e)}")
        raise
