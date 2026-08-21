"""Initial production schema.

Revision ID: 20260821_0001
Revises:
"""
from alembic import op
import sqlalchemy as sa

revision = "20260821_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "repo_projects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("repo_url", sa.String(500), nullable=False),
        sa.Column("repo_name", sa.String(255), nullable=False),
        sa.Column("branch", sa.String(255)),
        sa.Column("commit", sa.String(40)),
        sa.Column("local_path", sa.String(500), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column("access_token_hash", sa.String(64)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_repo_projects_access_token_hash", "repo_projects", ["access_token_hash"])
    op.create_table(
        "repo_files",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("repo_projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("path", sa.String(1000), nullable=False),
        sa.Column("language", sa.String(100)),
        sa.Column("file_type", sa.String(100)),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(128), nullable=False),
        sa.Column("importance_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("project_id", "path", name="uq_repo_file_project_path"),
    )
    op.create_index("ix_repo_files_project_id", "repo_files", ["project_id"])
    op.create_table(
        "code_chunks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("repo_projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_id", sa.Integer(), sa.ForeignKey("repo_files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_type", sa.String(50), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text()),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.Column("embedding_key", sa.String(255)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_code_chunks_project_id", "code_chunks", ["project_id"])
    op.create_index("ix_code_chunks_file_id", "code_chunks", ["file_id"])
    op.create_table(
        "repo_analyses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("repo_projects.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("overview", sa.Text(), nullable=False),
        sa.Column("tech_stack_json", sa.JSON(), nullable=False),
        sa.Column("architecture_summary", sa.Text(), nullable=False),
        sa.Column("folder_summary_json", sa.JSON(), nullable=False),
        sa.Column("important_files_json", sa.JSON(), nullable=False),
        sa.Column("request_flow", sa.Text(), nullable=False),
        sa.Column("data_flow", sa.Text(), nullable=False),
        sa.Column("setup_instructions", sa.Text(), nullable=False),
        sa.Column("reading_order_json", sa.JSON(), nullable=False),
        sa.Column("risks", sa.Text(), nullable=False),
        sa.Column("generated_report_markdown", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("repo_projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_chat_sessions_project_id", "chat_sessions", ["project_id"])
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("used_chunks_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_chat_messages_session_id", "chat_messages", ["session_id"])
    op.create_table(
        "analytics_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(30), nullable=False),
        sa.Column("repo_url", sa.String(500)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_analytics_events_event_type", "analytics_events", ["event_type"])


def downgrade() -> None:
    for table in (
        "analytics_events", "chat_messages", "chat_sessions", "repo_analyses",
        "code_chunks", "repo_files", "repo_projects",
    ):
        op.drop_table(table)
