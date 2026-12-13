"""Gradio front-end: submits a question to the API and live-streams the job's progress."""
import os
import time

import gradio as gr
import httpx

API_URL = os.getenv("API_URL", "http://localhost:8000")
POLL_SECONDS = 0.7
TIMEOUT_SECONDS = 180

STATUS_LABEL = {
    "queued": "⏳ Queued — waiting for a worker",
    "started": "⚙️ Processing",
    "finished": "✅ Completed",
    "failed": "❌ Failed",
}


def format_sources(sources: list[dict]) -> str:
    if not sources:
        return ""
    lines = ["### Sources"]
    for s in sources:
        lines.append(f"- **Page {s.get('page', '?')}** — `{s.get('source', '?')}`\n  > {s['snippet'].strip()}…")
    return "\n".join(lines)


def ask(question: str):
    """Generator: yields (status, logs, answer, sources) as the job progresses."""
    question = (question or "").strip()
    if not question:
        yield "Please enter a question.", "", "", ""
        return

    try:
        with httpx.Client(base_url=API_URL, timeout=10) as http:
            job_id = http.post("/chat", json={"query": question}).raise_for_status().json()["job_id"]
            started = time.time()
            logs = [f"Submitted — job id {job_id}"]
            yield STATUS_LABEL["queued"], "\n".join(logs), "", ""

            while time.time() - started < TIMEOUT_SECONDS:
                job = http.get(f"/jobs/{job_id}").raise_for_status().json()
                status = job["status"]
                shown = logs[:1] + job.get("logs", [])
                label = STATUS_LABEL.get(status, status)

                if status == "finished":
                    result = job["result"]
                    yield label, "\n".join(shown), result["answer"], format_sources(result["sources"])
                    return
                if status == "failed":
                    yield label, "\n".join(shown), f"**Error:** {job.get('error')}", ""
                    return

                yield label, "\n".join(shown), "", ""
                time.sleep(POLL_SECONDS)

            yield "❌ Timed out", "\n".join(logs), "The job took too long. Is a worker running?", ""
    except httpx.HTTPError as exc:
        yield "❌ Cannot reach the API", "", f"**Error:** {exc}\n\nIs the API running at `{API_URL}`?", ""


with gr.Blocks(title="Async RAG", analytics_enabled=False) as demo:
    gr.Markdown(
        "# 📄 Async RAG\n"
        "Ask a question about the indexed PDF. Your question is queued, a background worker "
        "retrieves relevant passages from Qdrant and asks Gemini, and progress is shown live."
    )
    with gr.Row():
        question = gr.Textbox(label="Your question", placeholder="What is the function of the alveoli?", scale=4)
        submit = gr.Button("Ask", variant="primary", scale=1)
    status = gr.Textbox(label="Status", interactive=False)
    logs = gr.Textbox(label="Progress log", lines=8, interactive=False)
    answer = gr.Markdown(label="Answer")
    sources = gr.Markdown()

    outputs = [status, logs, answer, sources]
    submit.click(ask, question, outputs)
    question.submit(ask, question, outputs)

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860)
