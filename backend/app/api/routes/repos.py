import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import get_db
from app.core.project_access import Actor, get_actor, require_project_access
from app.repo_analyzer.cloner import CloneError
from app.repo_analyzer.context_builder import build_file_tree
from app.repo_analyzer.scanner import ScanLimitError
from app.schemas.repo import (
    AnalyzeResponse,
    RepoAnalysisResponse,
    RepoAnalyzeRequest,
    RepoFileResponse,
    RepoProjectResponse,
)
from app.services.repo_service import RepoService
from app.services.job_service import JobService

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_repo(
    payload: RepoAnalyzeRequest,
    db: Session = Depends(get_db),
    actor: Actor | None = Depends(get_actor),
):
    logger.info("Analysis requested provider=%s model=%s branch=%s pinned_commit=%s", payload.provider, payload.model or "default", payload.branch or "default", bool(payload.commit))
    service = RepoService()
    jobs = JobService()
    owner_id = actor.user_id if actor else None
    job = jobs.create(db, "repository_analysis", owner_id=owner_id)
    try:
        project, analysis, access_token = jobs.run_inline(
            db,
            job,
            lambda: service.analyze_repository(
                db=db,
                repo_url=payload.repo_url,
                branch=payload.branch,
                commit=payload.commit,
                model=payload.model,
                provider=payload.provider,
                gemini_api_key=payload.gemini_api_key,
                owner_id=owner_id,
            ),
        )
        job.project_id = project.id
        db.add(job)
        db.commit()
    except (CloneError, ScanLimitError) as exc:
        logger.warning("Analysis rejected: %s", str(exc))
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected analysis failure")
        raise HTTPException(status_code=500, detail="Repository analysis failed. Review backend logs.") from exc
    return AnalyzeResponse(
        project_id=project.id,
        job_id=job.id,
        access_token=access_token,
        status=project.status,
        report=RepoAnalysisResponse.model_validate(analysis),
    )


@router.get("/{project_id}", response_model=RepoProjectResponse)
def get_project(
    project: models.RepoProject = Depends(require_project_access),
):
    return project


@router.get("/{project_id}/report", response_model=RepoAnalysisResponse)
def get_project_report(
    project_id: int,
    db: Session = Depends(get_db),
    _: models.RepoProject = Depends(require_project_access),
):
    analysis = db.query(models.RepoAnalysis).filter(models.RepoAnalysis.project_id == project_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Report not found")
    return analysis


@router.get("/{project_id}/files")
def get_project_files(
    project_id: int,
    db: Session = Depends(get_db),
    _: models.RepoProject = Depends(require_project_access),
):

    files = (
        db.query(models.RepoFile)
        .filter(models.RepoFile.project_id == project_id)
        .order_by(models.RepoFile.importance_score.desc(), models.RepoFile.path.asc())
        .all()
    )
    serialized_files = [RepoFileResponse.model_validate(file).model_dump() for file in files]
    return {
        "files": serialized_files,
        "tree": build_file_tree(serialized_files),
    }
