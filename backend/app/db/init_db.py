from sqlalchemy import inspect, text

from app.db.session import Base, engine


def init_db() -> None:
    from app.core.config import get_settings
    settings = get_settings()
    if settings.app_mode == "production":
        if not inspect(engine).has_table("repo_projects"):
            raise RuntimeError("Database schema is missing; run 'alembic upgrade head'")
        return

    Base.metadata.create_all(bind=engine)
    columns = {column["name"] for column in inspect(engine).get_columns("repo_projects")}
    if "access_token_hash" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE repo_projects ADD COLUMN access_token_hash VARCHAR(64)")
            )
    if "owner_id" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text("ALTER TABLE repo_projects ADD COLUMN owner_id VARCHAR(255)")
            )
