import json

from fastapi import APIRouter, BackgroundTasks, Body, Depends, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user, get_db
from app.core.queue import enqueue_task
from app.extraction.queue_tasks import (
    extract_insights_async,
    extract_key_findings_async,
    process_document_async as queue_process_document_async,
    process_insights_async as queue_process_insights_async,
)
from app.extraction.tasks import (
    process_document_async as local_process_document_async,
    process_insights_async as local_process_insights_async,
)
from app.schemas import AskQuestionRequest, CommentCreate, ProjectCreate, ProjectUpdate
from app.services import (
    benchmark_service,
    comment_service,
    decision_engine,
    project_service,
    rag_service,
)
from app.services.s3_service import upload_fileobj as s3_upload

router = APIRouter()


# ── CRUD ───────────────────────────────────────────────────────────────────


@router.post("/projects")
async def create_project(
    project: ProjectCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Create a new diligence project."""
    try:
        return project_service.create_project(
            db, user_id=user.id, name=project.name, description=project.description
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create project: {str(e)}")


@router.get("/projects")
async def get_projects(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """List all projects for the current user."""
    try:
        return {"projects": project_service.get_projects(db, user.id)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch projects: {str(e)}")


@router.get("/projects/{project_id}")
async def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get a single project with its files."""
    try:
        project = project_service.get_project_with_files(db, project_id, user.id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        return {"project": project}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch project: {str(e)}")


@router.patch("/projects/{project_id}")
async def update_project(
    project_id: int,
    project_update: ProjectUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Update a project's name, description, status, or team members."""
    try:
        team_members_data = None
        if project_update.team_members is not None:
            team_members_data = [tm.model_dump() for tm in project_update.team_members]

        updated = project_service.update_project(
            db,
            project_id,
            user.id,
            name=project_update.name,
            description=project_update.description,
            status=project_update.status,
            team_members=team_members_data,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Project not found")
        return updated
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update project: {str(e)}")


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Delete a project and all associated files, insights, and vectors."""
    try:
        result = project_service.delete_project(db, project_id, user.id)
        if not result:
            raise HTTPException(status_code=404, detail="Project not found")
        return {"message": "Project deleted successfully", "project_id": project_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete project: {str(e)}")


# ── Project-file management ───────────────────────────────────────────────


@router.post("/projects/{project_id}/files")
async def upload_project_file(
    project_id: int,
    file: UploadFile,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Upload a file to a project and queue background processing."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        await file.seek(0)
        s3_key = f"{user.id}/{project_id}/{file.filename}"
        s3_upload(s3_key, file.file, content_type=file.content_type)

        project_file = project_service.create_project_file(db, project_id, file.filename, s3_key)

        # Enqueue task to worker instead of using BackgroundTasks
        # This keeps the web service lightweight
        try:
            job_id = enqueue_task(
                queue_process_document_async,
                project_file["id"],
                project_id,
                s3_key,
                job_id=f"process_file_{project_file['id']}",
                description=f"Process {file.filename} for project {project_id}"
            )
        except ValueError as queue_error:
            # Queue unavailable (common on local Windows) -> fallback to in-process task
            background_tasks.add_task(
                local_process_document_async,
                project_file_id=project_file["id"],
                project_id=project_id,
            )
            import logging
            logging.warning(f"Could not enqueue task, using local fallback: {queue_error}")

        return {
            "id": project_file["id"],
            "filename": project_file["filename"],
            "status": "pending",
            "message": "File uploaded, processing queued",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload file: {str(e)}")


@router.get("/projects/{project_id}/files/{file_id}/status")
async def get_file_status(
    project_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get the processing status of a project file."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        status = project_service.get_file_status(db, project_id, file_id)
        if not status:
            raise HTTPException(status_code=404, detail="File not found")
        return status
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch file status: {str(e)}")


@router.delete("/projects/{project_id}/files/{file_id}")
async def delete_project_file(
    project_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Delete a project file and all associated data."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        result = project_service.delete_project_file(db, project_id, file_id)
        if result is None:
            raise HTTPException(status_code=404, detail="File not found")

        return {"message": "File deleted successfully", "file_id": file_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete file: {str(e)}")


@router.post("/projects/{project_id}/files/{file_id}/reprocess")
async def reprocess_file(
    project_id: int,
    file_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Clear old data and re-run the full processing pipeline for a file."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        ok = project_service.reset_file_for_reprocess(db, project_id, file_id)
        if not ok:
            raise HTTPException(status_code=404, detail="File not found")

        try:
            enqueue_task(
                queue_process_document_async,
                file_id,
                project_id,
                "",
                job_id=f"reprocess_file_{file_id}",
                description=f"Reprocess file {file_id} for project {project_id}",
            )
        except ValueError as queue_error:
            background_tasks.add_task(
                local_process_document_async,
                project_file_id=file_id,
                project_id=project_id,
            )
            import logging
            logging.warning(f"Could not enqueue reprocess task, using local fallback: {queue_error}")

        return {"message": "Reprocessing started", "file_id": file_id, "status": "pending"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reprocess file: {str(e)}")


@router.patch("/projects/{project_id}/files/{file_id}/categories")
async def update_file_categories(
    project_id: int,
    file_id: int,
    background_tasks: BackgroundTasks,
    categories: list[str] = Body(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Update the category tags for a project file."""
    from app.db.schema import ProjectFile

    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        project_file = (
            db.query(ProjectFile)
            .filter(
                ProjectFile.id == file_id,
                ProjectFile.project_id == project_id,
            )
            .first()
        )

        if not project_file:
            raise HTTPException(status_code=404, detail="File not found")

        # Validate categories
        valid_categories = {"Clinical", "Regulatory", "Manufacturing", "IP", "Commercial", "Other"}
        categories = [c for c in categories if c in valid_categories]

        project_file.categories = categories

        # If file is already processed and has categories, queue insights extraction
        will_extract = (
            categories and project_file.status == "completed" and project_file.document_id
        )
        if will_extract:
            project_file.status = "processing"

        db.commit()

        if will_extract:
            try:
                enqueue_task(
                    queue_process_insights_async,
                    project_file.id,
                    project_id,
                    job_id=f"insights_file_{file_id}",
                    description=f"Extract insights for file {file_id}"
                )
            except ValueError as queue_error:
                # Queue unavailable (common on local Windows) -> fallback to in-process task
                background_tasks.add_task(
                    local_process_insights_async,
                    project_file_id=project_file.id,
                    project_id=project_id,
                )
                import logging
                logging.warning(f"Could not enqueue insights task, using local fallback: {queue_error}")

        return {
            "file_id": file_id,
            "categories": categories,
            "status": project_file.status,
            "message": "Categories updated successfully",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update categories: {str(e)}")


@router.patch("/projects/{project_id}/files/{file_id}/document-date")
async def update_document_date(
    project_id: int,
    file_id: int,
    document_date: str = Body(..., embed=True),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Update the document date for a project file."""
    from datetime import datetime as dt

    from app.db.schema import Document, ProjectFile

    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        project_file = (
            db.query(ProjectFile)
            .filter(
                ProjectFile.id == file_id,
                ProjectFile.project_id == project_id,
            )
            .first()
        )

        if not project_file:
            raise HTTPException(status_code=404, detail="File not found")
        if not project_file.document_id:
            raise HTTPException(status_code=400, detail="File has not been processed yet")

        doc = db.query(Document).filter(Document.id == project_file.document_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        # Parse the date string (ISO format from frontend)
        parsed_date = dt.fromisoformat(document_date.replace("Z", "+00:00"))
        doc.document_date = parsed_date
        db.commit()

        # Invalidate cached benchmarks so they are re-fetched with new date filter
        from app.db.schema import ProjectInsight

        db.query(ProjectInsight).filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "benchmark",
        ).delete()
        db.commit()

        return {
            "file_id": file_id,
            "document_date": doc.document_date,
            "message": "Document date updated successfully",
        }
    except HTTPException:
        raise
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid date format")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update document date: {str(e)}")


@router.get("/projects/{project_id}/files/{file_id}/signed-url")
async def get_file_signed_url(
    project_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get a signed URL to view/download a project file."""
    from app.services.s3_service import generate_signed_url

    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        file_info = project_service.get_file_status(db, project_id, file_id)
        if not file_info:
            raise HTTPException(status_code=404, detail="File not found")

        # Get the s3_key from the project file
        from app.db.schema import ProjectFile

        project_file = (
            db.query(ProjectFile)
            .filter(
                ProjectFile.id == file_id,
                ProjectFile.project_id == project_id,
            )
            .first()
        )

        if not project_file:
            raise HTTPException(status_code=404, detail="File not found")

        signed_url = generate_signed_url(project_file.s3_key)

        return {
            "url": signed_url,
            "filename": project_file.filename,
            "expires_in": 3600,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate signed URL: {str(e)}")


@router.get("/projects/{project_id}/source-url")
async def get_source_url_by_filename(
    project_id: int,
    filename: str,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get a signed URL for a source file by filename."""
    from app.db.schema import ProjectFile
    from app.services.s3_service import generate_signed_url

    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        # Find file by filename in this project
        project_file = (
            db.query(ProjectFile)
            .filter(
                ProjectFile.project_id == project_id,
                ProjectFile.filename == filename,
            )
            .first()
        )

        if not project_file:
            raise HTTPException(status_code=404, detail="File not found")

        signed_url = generate_signed_url(project_file.s3_key)

        return {
            "url": signed_url,
            "filename": project_file.filename,
            "file_id": project_file.id,
            "expires_in": 3600,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate signed URL: {str(e)}")


@router.get("/projects/{project_id}/source-file")
async def stream_source_file_by_filename(
    project_id: int,
    filename: str,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Stream a source file by filename through the API (avoids client-side CORS)."""
    from app.db.schema import ProjectFile
    from app.services.s3_service import get_object_stream

    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        project_file = (
            db.query(ProjectFile)
            .filter(
                ProjectFile.project_id == project_id,
                ProjectFile.filename == filename,
            )
            .first()
        )

        if not project_file:
            raise HTTPException(status_code=404, detail="File not found")

        body, _content_type, _content_length = get_object_stream(project_file.s3_key)

        # pdf.js needs the full file (random access), not a stream.
        # Read into memory so the response has Content-Length and works with pdf.js.
        file_bytes = body.read()

        return Response(
            content=file_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{project_file.filename}"',
                "Content-Length": str(len(file_bytes)),
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to stream file: {str(e)}")


# ── Project analysis endpoints ─────────────────────────────────────────────


@router.get("/projects/{project_id}/key_findings")
async def get_key_findings(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Key findings extracted from processed documents."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        key_findings, status = await run_in_threadpool(rag_service.get_key_findings, db, project_id)
        return {"status": status, "key_findings": key_findings}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch key findings: {str(e)}")


@router.get("/projects/{project_id}/risks")
async def get_risks(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Risk analysis for a project."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        risks, status = await run_in_threadpool(rag_service.get_risks, db, project_id)
        return {"status": status, "risks": risks}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch risks: {str(e)}")


@router.get("/projects/{project_id}/molecule")
async def get_molecule_data(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Molecule / drug-compound data from pre-extracted insights."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        molecule, status = await run_in_threadpool(rag_service.get_molecule_data, db, project_id)
        return {"status": status, "molecule": molecule}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch molecule data: {str(e)}")


@router.get("/projects/{project_id}/clinical_highlights")
async def get_clinical_highlights(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Clinical trial highlights for a project."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        highlights, status = await run_in_threadpool(
            rag_service.get_clinical_highlights, db, project_id
        )
        return {"status": status, "clinical_highlights": highlights}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch clinical highlights: {str(e)}"
        )


@router.get("/projects/{project_id}/strategic_highlights")
async def get_strategic_highlights(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Strategic highlights for a project."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        highlights, status = await run_in_threadpool(
            rag_service.get_strategic_highlights, db, project_id
        )
        return {"status": status, "strategic_highlights": highlights}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to fetch strategic highlights: {str(e)}"
        )


@router.get("/projects/{project_id}/assets")
async def get_asset_sections(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Asset hub sections from pre-extracted insights."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        assets, status = await run_in_threadpool(rag_service.get_asset_sections, db, project_id)
        return {"status": status, "assets": assets}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch assets: {str(e)}")


# ── Comments ───────────────────────────────────────────────────────────────


@router.post("/projects/{project_id}/comments")
async def create_comment(
    project_id: int,
    payload: CommentCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Create a comment on a project category or document."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        comment = comment_service.create_comment(
            db,
            project_id=project_id,
            user_id=user.id,
            user_email=getattr(user, "email", user.id),
            content=payload.content,
            category=payload.category,
            file_id=payload.file_id,
            parent_id=payload.parent_id,
        )
        return comment
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create comment: {str(e)}")


@router.get("/projects/{project_id}/comments")
async def get_comments(
    project_id: int,
    category: str | None = None,
    file_id: int | None = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """List comments for a project, optionally filtered by category or file."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        comments = comment_service.get_comments(db, project_id, category=category, file_id=file_id)
        return {"comments": comments}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch comments: {str(e)}")


@router.delete("/projects/{project_id}/comments/{comment_id}")
async def delete_comment(
    project_id: int,
    comment_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Delete own comment."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        deleted = comment_service.delete_comment(db, comment_id, user.id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Comment not found or not yours")
        return {"message": "Comment deleted", "comment_id": comment_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete comment: {str(e)}")


@router.get("/projects/{project_id}/comments/counts")
async def get_comment_counts(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get comment counts by category for badge display."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        counts = comment_service.get_comment_counts(db, project_id)
        return {"counts": counts}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch comment counts: {str(e)}")


# ── Benchmarking & Decision Metrics ────────────────────────────────────────


@router.get("/projects/{project_id}/benchmarks")
async def get_benchmarks(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """NCBI competitive benchmarking data for a project."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        result = await benchmark_service.get_competitive_benchmarks(db, project_id)
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch benchmarks: {str(e)}")


@router.get("/projects/{project_id}/decision_metrics")
async def get_decision_metrics(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Computed decision support metrics from project insights."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")
        result = await run_in_threadpool(benchmark_service.get_decision_metrics, db, project_id)
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch decision metrics: {str(e)}")


@router.get("/projects/{project_id}/decision_support")
async def get_decision_support(
    project_id: int,
    overrides: str | None = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Unified decision support: Bayesian POS, risk scores, regulatory readiness, explainability."""
    try:
        if not project_service.verify_project_ownership(db, project_id, user.id):
            raise HTTPException(status_code=404, detail="Project not found")

        parsed_overrides = None
        if overrides:
            try:
                parsed_overrides = json.loads(overrides)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="Invalid overrides JSON")

        result = await run_in_threadpool(
            decision_engine.get_decision_support, db, project_id, parsed_overrides
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to compute decision support: {str(e)}")


# ── Stub / TODO endpoints ──────────────────────────────────────────────────


@router.get("/projects/{project_id}/market_potential")
async def get_market_potential(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    # TODO: Implement market analysis
    return {"market_potential": None}


@router.get("/projects/{project_id}/metrics")
async def get_metrics(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    # TODO: Implement metrics calculation
    return {
        "metrics": {
            "risk_score": None,
            "completeness": None,
            "regulatory_readiness": None,
            "clinical_viability": None,
            "commercial_potential": None,
        }
    }


@router.get("/projects/{project_id}/team_questions")
async def get_team_questions(
    project_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    # TODO: Implement team questions storage/retrieval
    return {"team_questions": []}


@router.post("/projects/{project_id}/ask")
async def ask_question(
    project_id: int,
    payload: AskQuestionRequest,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    if not project_service.verify_project_ownership(db, project_id, user.id):
        raise HTTPException(status_code=404, detail="Project not found")

    question = payload.question.strip()
    section = (payload.section or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is required")
    if section.lower() == "all sections":
        section = ""

    answer, citations = await run_in_threadpool(
        rag_service.answer_question,
        db,
        project_id,
        question,
        section,
    )

    def event_stream():
        chunk_size = 220
        for i in range(0, len(answer), chunk_size):
            yield f"data: {json.dumps({'type': 'chunk', 'content': answer[i : i + chunk_size]})}\n\n"

        yield f"data: {json.dumps({'type': 'citations', 'citations': citations})}\n\n"
        yield 'data: {"type": "done"}\n\n'

    return StreamingResponse(event_stream(), media_type="text/event-stream")
