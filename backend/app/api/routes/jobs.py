from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.core.project_access import Actor, get_actor, is_project_authorized
from app.db import models
from app.db.session import get_db
from app.schemas.jobs import JobResponse
from app.services.job_service import JobService

router = APIRouter()


def require_job_access(
    job_id: str,
    db: Session = Depends(get_db),
    project_token: str | None = Header(default=None, alias="X-Project-Token"),
    actor: Actor | None = Depends(get_actor),
) -> models.AnalysisJob:
    job = db.query(models.AnalysisJob).filter(models.AnalysisJob.id == job_id).first()
    project = db.query(models.RepoProject).filter(models.RepoProject.id == job.project_id).first() if job and job.project_id else None
    if not job or not is_project_authorized(project, project_token, actor):
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job: models.AnalysisJob = Depends(require_job_access)):
    return job


@router.post("/{job_id}/cancel", response_model=JobResponse)
def cancel_job(
    db: Session = Depends(get_db),
    job: models.AnalysisJob = Depends(require_job_access),
):
    JobService().cancel(db, job)
    db.refresh(job)
    return job
