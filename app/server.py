from fastapi import Depends, FastAPI, HTTPException
from rq import Queue
from rq.exceptions import NoSuchJobError
from rq.job import Job

from .client.rq_client import get_queue
from .config import get_settings
from .schemas import ChatRequest, ChatResponse, JobResponse

app = FastAPI(
    title="Async RAG",
    description="Ask questions about a PDF. Answers are produced by a background worker.",
)


@app.get("/health")
def health(queue: Queue = Depends(get_queue)):
    queue.connection.ping()
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse, status_code=202)
def chat(body: ChatRequest, queue: Queue = Depends(get_queue)):
    s = get_settings()
    # Enqueue by import path so the API process never loads the models.
    job = queue.enqueue(
        "app.worker.process_query",
        body.query,
        job_timeout=s.job_timeout,
        result_ttl=s.result_ttl,
    )
    return ChatResponse(job_id=job.id)


@app.get("/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: str, queue: Queue = Depends(get_queue)):
    try:
        job = Job.fetch(job_id, connection=queue.connection)
    except NoSuchJobError:
        raise HTTPException(status_code=404, detail="Job not found")

    status = job.get_status()
    logs = job.meta.get("logs", [])
    if status == "finished":
        return JobResponse(job_id=job_id, status=status, logs=logs, result=job.return_value())
    if status == "failed":
        last = job.latest_result()
        error = (last.exc_string or "").strip().splitlines()[-1] if last and last.exc_string else "unknown"
        return JobResponse(job_id=job_id, status=status, logs=logs, error=error)
    return JobResponse(job_id=job_id, status=status, logs=logs)
