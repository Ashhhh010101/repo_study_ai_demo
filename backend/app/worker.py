"""Secret-free Redis worker boundary.

Repository BYOK jobs are deliberately not consumed here: an API key may not be
serialized into the queue. Deployments can register operations whose payloads
contain no credentials, or add a reviewed ephemeral secret-handoff adapter.
"""
import json
import logging

from app.adapters.jobs import RedisJobExecutor
from app.core.config import get_settings

logger = logging.getLogger("repo_study_ai.worker")


def run() -> None:
    settings = get_settings()
    if settings.job_backend != "worker" or not settings.redis_url:
        raise RuntimeError("Worker requires JOB_BACKEND=worker and REDIS_URL")
    queue = RedisJobExecutor(settings.redis_url, settings.redis_socket_timeout_seconds)
    logger.info("worker.start backend=redis")
    while True:
        item = queue.client.brpop("repo-study:jobs", timeout=5)
        if not item:
            continue
        message = json.loads(item[1])
        logger.error(
            "worker.unsupported job_id=%s operation=%s",
            message.get("job_id"),
            message.get("operation"),
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    run()
