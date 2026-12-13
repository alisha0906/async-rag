import fakeredis
import pytest
from fastapi.testclient import TestClient
from rq import Queue

from app import rag
from app.client.rq_client import get_queue
from app.server import app


@pytest.fixture
def client(monkeypatch):
    # is_async=False runs jobs inline, so no worker or Redis server is needed.
    queue = Queue(connection=fakeredis.FakeRedis(), is_async=False)
    app.dependency_overrides[get_queue] = lambda: queue
    monkeypatch.setattr(
        rag,
        "answer_query",
        lambda q, on_stage=None: {
            "answer": f"echo: {q}",
            "sources": [{"source": "a.pdf", "page": "3", "snippet": "text"}],
        },
    )
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_chat_then_fetch_result(client):
    r = client.post("/chat", json={"query": "what is x?"})
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    job = client.get(f"/jobs/{job_id}").json()
    assert job["status"] == "finished"
    assert job["result"]["answer"] == "echo: what is x?"
    assert job["result"]["sources"][0]["page"] == "3"


def test_chat_rejects_empty_query(client):
    assert client.post("/chat", json={"query": ""}).status_code == 422


def test_unknown_job_is_404(client):
    assert client.get("/jobs/does-not-exist").status_code == 404


def test_failed_job_reports_error(client, monkeypatch):
    def boom(q, on_stage=None):
        raise RuntimeError("qdrant down")

    monkeypatch.setattr(rag, "answer_query", boom)
    job_id = client.post("/chat", json={"query": "q"}).json()["job_id"]
    job = client.get(f"/jobs/{job_id}").json()
    assert job["status"] == "failed"
    assert "qdrant down" in job["error"]


def test_job_exposes_progress_logs(client, monkeypatch):
    def staged(q, on_stage=None):
        on_stage("Searching Qdrant")
        on_stage("Generating answer")
        return {"answer": "ok", "sources": []}

    monkeypatch.setattr(rag, "answer_query", staged)
    job_id = client.post("/chat", json={"query": "q"}).json()["job_id"]
    logs = client.get(f"/jobs/{job_id}").json()["logs"]
    assert any("Searching Qdrant" in line for line in logs)
    assert any("Generating answer" in line for line in logs)
    assert "Done" in logs[-1]
