"""RQ job entrypoint. Start a worker with:  rq worker"""
from datetime import datetime, timezone

from rq import get_current_job

from . import rag


def process_query(user_query: str) -> dict:
    job = get_current_job()

    def log(message: str) -> None:
        # Progress is stored in the job's metadata so the API can show it to the user.
        if job is None:
            return
        job.meta.setdefault("logs", []).append(
            f"{datetime.now(timezone.utc).strftime('%H:%M:%S')}  {message}"
        )
        job.save_meta()

    log("Worker picked up the job")
    result = rag.answer_query(user_query, on_stage=log)
    log("Done")
    return result
