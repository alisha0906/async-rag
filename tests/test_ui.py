import fakeredis
import pytest
from fastapi.testclient import TestClient
from rq import Queue

from app import rag
from app.client.rq_client import get_queue
from app.server import app
from ui import app as ui


@pytest.fixture
def wired(monkeypatch):
    queue = Queue(connection=fakeredis.FakeRedis(), is_async=False)
    app.dependency_overrides[get_queue] = lambda: queue
    test_client = TestClient(app)
    monkeypatch.setattr(ui.httpx, "Client", lambda **kw: test_client)  # UI talks to the in-process API

    def fake_answer(q, on_stage=None):
        on_stage("Searching Qdrant")
        return {"answer": "42", "sources": [{"source": "a.pdf", "page": "7", "snippet": "the answer"}]}

    monkeypatch.setattr(rag, "answer_query", fake_answer)
    yield
    app.dependency_overrides.clear()


def test_ui_streams_logs_then_answer(wired):
    updates = list(ui.ask("What is it?"))
    status, logs, answer, sources = updates[-1]
    assert "Completed" in status
    assert "Searching Qdrant" in logs
    assert answer == "42"
    assert "Page 7" in sources


def test_ui_rejects_empty_question():
    status, *_ = list(ui.ask("  "))[0]
    assert "enter a question" in status
