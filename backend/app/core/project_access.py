import hashlib
import secrets
from dataclasses import dataclass
import re

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.db import models
from app.db.session import get_db
from app.core.config import get_settings


@dataclass(frozen=True)
class Actor:
    user_id: str


def get_actor(user_id: str | None = Header(default=None, alias="X-User-ID")) -> Actor | None:
    settings = get_settings()
    if settings.auth_backend == "project_token":
        return None
    if not user_id or not re.fullmatch(r"[A-Za-z0-9._:@-]{1,255}", user_id):
        raise HTTPException(status_code=401, detail="A trusted user identity is required")
    return Actor(user_id=user_id)


def is_project_authorized(
    project: models.RepoProject | None,
    project_token: str | None,
    actor: Actor | None,
) -> bool:
    if not project:
        return False
    if get_settings().auth_backend == "trusted_header":
        return bool(actor and project.owner_id and secrets.compare_digest(actor.user_id, project.owner_id))
    supplied_hash = hash_project_token(project_token) if project_token else ""
    return bool(project.access_token_hash and secrets.compare_digest(supplied_hash, project.access_token_hash))


def create_project_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, hash_project_token(token)


def hash_project_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def require_project_access(
    project_id: int,
    db: Session = Depends(get_db),
    project_token: str | None = Header(default=None, alias="X-Project-Token"),
    actor: Actor | None = Depends(get_actor),
) -> models.RepoProject:
    project = (
        db.query(models.RepoProject)
        .filter(models.RepoProject.id == project_id)
        .first()
    )
    if not is_project_authorized(project, project_token, actor):
        raise HTTPException(status_code=404, detail="Project not found")
    return project
