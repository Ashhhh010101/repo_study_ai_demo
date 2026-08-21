from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db import models


class CleanupPlanner:
    """Produces bounded cleanup candidates; deletion is left to an operator-owned task."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def plan(self, db: Session, now: datetime | None = None) -> dict[str, list[int | str]]:
        now = now or datetime.utcnow()
        project_cutoff = now - timedelta(hours=self.settings.cleanup_project_ttl_hours)
        job_cutoff = now - timedelta(hours=self.settings.cleanup_failed_job_ttl_hours)
        projects = (
            db.query(models.RepoProject.id)
            .filter(models.RepoProject.updated_at < project_cutoff)
            .order_by(models.RepoProject.updated_at)
            .limit(100)
            .all()
        )
        jobs = (
            db.query(models.AnalysisJob.id)
            .filter(
                models.AnalysisJob.state.in_(["FAILED", "CANCELLED"]),
                models.AnalysisJob.updated_at < job_cutoff,
            )
            .order_by(models.AnalysisJob.updated_at)
            .limit(100)
            .all()
        )
        return {
            "project_ids": [row[0] for row in projects],
            "job_ids": [row[0] for row in jobs],
        }
