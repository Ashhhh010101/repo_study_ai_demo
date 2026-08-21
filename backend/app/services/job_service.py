from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from enum import Enum
from typing import TypeVar
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db import models

T = TypeVar("T")


class JobState(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class JobService:
    """Owns lifecycle transitions independently from where work executes."""

    def create(self, db: Session, operation: str, owner_id: str | None = None, idempotency_key: str | None = None) -> models.AnalysisJob:
        if idempotency_key:
            existing = db.query(models.AnalysisJob).filter(models.AnalysisJob.idempotency_key == idempotency_key).first()
            if existing:
                return existing
        job = models.AnalysisJob(id=str(uuid4()), operation=operation, state=JobState.QUEUED.value, owner_id=owner_id, idempotency_key=idempotency_key)
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    def run_inline(self, db: Session, job: models.AnalysisJob, task: Callable[[], T]) -> T:
        if job.cancellation_requested:
            self._transition(db, job, JobState.CANCELLED)
            raise RuntimeError("Job was cancelled")
        job.attempts += 1
        job.started_at = datetime.utcnow()
        self._transition(db, job, JobState.RUNNING)
        try:
            result = task()
        except Exception as exc:
            job.error_message = type(exc).__name__
            job.completed_at = datetime.utcnow()
            self._transition(db, job, JobState.FAILED)
            raise
        job.completed_at = datetime.utcnow()
        self._transition(db, job, JobState.COMPLETED)
        return result

    def cancel(self, db: Session, job: models.AnalysisJob) -> None:
        job.cancellation_requested = True
        if job.state == JobState.QUEUED.value:
            job.completed_at = datetime.utcnow()
            job.state = JobState.CANCELLED.value
        db.add(job)
        db.commit()

    @staticmethod
    def _transition(db: Session, job: models.AnalysisJob, state: JobState) -> None:
        job.state = state.value
        db.add(job)
        db.commit()
        db.refresh(job)
