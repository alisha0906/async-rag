# Async RAG

[![CI](https://github.com/alisha0906/async-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/alisha0906/async-rag/actions)

A Retrieval-Augmented Generation (RAG) service that answers questions about a PDF **asynchronously**.
The API accepts a question and returns a job id immediately; a background worker performs vector
retrieval and the LLM call, and the client polls for the answer with cited sources.

## Why async?
LLM calls take seconds. Running them inside the request handler ties up web workers and makes
timeouts and traffic spikes painful. Offloading to a queue gives you:
- a fast, non-blocking API (`202 Accepted` + job id),
- independent scaling of API and workers,
- retries, timeouts and result TTLs handled by the queue,
- failures reported per job instead of crashing a request.

## Web UI
A Gradio page lets you ask a question and **watch it move through the pipeline** — queued →
worker picked up → searching Qdrant → generating answer → done — then shows the answer with
cited sources. The worker writes these progress messages to the RQ job metadata, and the API
returns them as `logs` on `GET /jobs/{id}`.

```
Status:  ⚙️ Processing
Progress log:
  Submitted — job id 3f2c…
  14:02:11  Worker picked up the job
  14:02:11  Searching Qdrant for the top 4 relevant chunks
  14:02:12  Retrieved 4 chunks (pages: 5, 6, 6, 9)
  14:02:12  Generating answer with gemini-2.5-flash
```

## Architecture
```mermaid
flowchart LR
    U[Gradio UI] -- "POST /chat, poll /jobs/id" --> A[FastAPI]
    C[Client] -- "POST /chat" --> A
    A -- enqueue --> Q[(Redis / Valkey<br/>RQ queue)]
    Q --> W[RQ Worker]
    W -- "similarity search (top-k)" --> V[(Qdrant)]
    W -- "prompt + context" --> L[Gemini LLM]
    W -- "answer + sources" --> Q
    C -- "GET /jobs/{id}" --> A
    I[scripts/index.py] -- "chunk + embed PDF" --> V
```

**Pipeline:** PDF → `RecursiveCharacterTextSplitter` (1000 chars / 200 overlap) → Gemini embeddings
(`gemini-embedding-001`) → Qdrant. At query time the top-k chunks are retrieved and passed to
Gemini (via its OpenAI-compatible endpoint) with a prompt that restricts answers to the context
and asks for page citations.

## Stack
FastAPI · Gradio · Pydantic · RQ + Redis/Valkey · Qdrant · LangChain · Gemini · Docker Compose · pytest · GitHub Actions

## Project structure
```
app/
  config.py          # settings from environment variables
  rag.py             # retrieval + generation (lazy-loaded clients)
  worker.py          # RQ job entrypoint
  server.py          # FastAPI routes
  schemas.py         # request/response models
  client/rq_client.py
ui/app.py            # Gradio front-end with live progress log
scripts/index.py     # PDF indexing CLI
tests/               # API + RAG tests (no external services needed)
data/                # put your PDFs here (git-ignored)
Dockerfile, docker-compose.yml
```

## Quick start
```bash
git clone https://github.com/alisha0906/async-rag.git && cd async-rag
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # add your GOOGLE_API_KEY

docker compose up -d            # Valkey (:6379) + Qdrant (:6333)
python -m scripts.index data/your.pdf

rq worker                       # terminal 1 (Linux/macOS/WSL; RQ needs fork)
python -m app.main              # terminal 2

pip install -r requirements-ui.txt
python -m ui.app                # terminal 3 -> open http://localhost:7860
```
Or run everything in containers: `docker compose --profile app up -d --build`
(index the PDF first from your host as above). The UI is then at http://localhost:7860.

## API
Interactive docs at http://localhost:8000/docs

| Method | Path | Description |
|---|---|---|
| POST | `/chat` | Body `{"query": "..."}` → `202 {"job_id", "status": "queued"}` |
| GET | `/jobs/{job_id}` | Job status and progress `logs`; `result` when finished, `error` when failed |
| GET | `/health` | Checks API and Redis connectivity |

```bash
curl -X POST localhost:8000/chat -H 'content-type: application/json' \
     -d '{"query": "What is the function of the alveoli?"}'
# {"job_id":"3f2c...","status":"queued"}

curl localhost:8000/jobs/3f2c...
# {"job_id":"3f2c...","status":"finished",
#  "result":{"answer":"... (page 6)","sources":[{"source":"data/doc.pdf","page":"6","snippet":"..."}]}}
```

## Configuration
All settings are environment variables (see `.env.example`): `GOOGLE_API_KEY` (required),
`CHAT_MODEL`, `EMBEDDING_MODEL`, `TOP_K`, `CHUNK_SIZE`, `CHUNK_OVERLAP`, `QDRANT_URL`,
`QDRANT_COLLECTION`, `REDIS_HOST`, `REDIS_PORT`, `JOB_TIMEOUT`, `RESULT_TTL`.

## Tests
```bash
pip install -r requirements-dev.txt
pytest
```
Tests use `fakeredis` and synchronous RQ execution, so they need no Redis, Qdrant or API key.

## Design notes
- Jobs are enqueued by import path (`"app.worker.process_query"`), so the API process never loads
  embedding models or the Qdrant client.
- Model and DB clients are created lazily and cached, keeping imports and tests fast.
- Answers include the retrieved sources so users can verify them.

## Roadmap
- Streaming responses, conversation memory
- Hybrid search + reranking
- Multi-document ingestion with metadata filters
- Retrieval evaluation (hit rate / MRR) on a small QA set
