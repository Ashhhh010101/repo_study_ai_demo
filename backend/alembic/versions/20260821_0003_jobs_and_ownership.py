"""Add job lifecycle and project ownership.

Revision ID: 20260821_0003
Revises: 20260821_0002
"""
from alembic import op
import sqlalchemy as sa

revision = "20260821_0003"
down_revision = "20260821_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("repo_projects", sa.Column("owner_id", sa.String(255)))
    op.create_index("ix_repo_projects_owner_id", "repo_projects", ["owner_id"])
    op.create_table(
        "analysis_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("repo_projects.id", ondelete="CASCADE")),
        sa.Column("owner_id", sa.String(255)),
        sa.Column("operation", sa.String(100), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(128), unique=True),
        sa.Column("cancellation_requested", sa.Boolean(), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column("started_at", sa.DateTime()),
        sa.Column("completed_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_analysis_jobs_project_id", "analysis_jobs", ["project_id"])
    op.create_index("ix_analysis_jobs_owner_id", "analysis_jobs", ["owner_id"])
    op.create_index("ix_analysis_jobs_state", "analysis_jobs", ["state"])
    op.create_index("ix_analysis_jobs_idempotency_key", "analysis_jobs", ["idempotency_key"], unique=True)


def downgrade() -> None:
    op.drop_table("analysis_jobs")
    op.drop_index("ix_repo_projects_owner_id", table_name="repo_projects")
    op.drop_column("repo_projects", "owner_id")
