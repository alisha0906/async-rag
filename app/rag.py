"""Retrieval + generation. Heavy clients are created lazily so importing is cheap."""
from functools import lru_cache
from typing import Any, Callable, Optional

from openai import OpenAI

from .config import get_settings

SYSTEM_PROMPT = """You are a helpful AI assistant that answers questions about a PDF document.
Use ONLY the context below. Cite page numbers like "(page 12)" when you use a passage.
If the answer is not in the context, say you could not find it in the document.

Context:
{context}"""


@lru_cache
def get_llm() -> OpenAI:
    s = get_settings()
    # Gemini exposes an OpenAI-compatible endpoint, so the OpenAI SDK works as-is.
    return OpenAI(api_key=s.google_api_key, base_url=s.llm_base_url)


@lru_cache
def get_vector_store() -> Any:
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    from langchain_qdrant import QdrantVectorStore

    s = get_settings()
    embeddings = GoogleGenerativeAIEmbeddings(
        model=s.embedding_model, google_api_key=s.google_api_key
    )
    return QdrantVectorStore.from_existing_collection(
        url=s.qdrant_url, collection_name=s.qdrant_collection, embedding=embeddings
    )


def build_context(docs: list) -> str:
    return "\n\n---\n\n".join(
        f"[page {d.metadata.get('page_label', '?')} | {d.metadata.get('source', '?')}]\n"
        f"{d.page_content}"
        for d in docs
    )


def answer_query(query: str, on_stage: Optional[Callable[[str], None]] = None) -> dict:
    """Retrieve the top-k chunks for `query` and ask the LLM to answer from them.

    `on_stage` is called with a human-readable message as each step starts.
    """
    log = on_stage or (lambda msg: None)
    s = get_settings()

    log("Loading vector store and embedding model")
    store = get_vector_store()
    log(f"Searching Qdrant for the top {s.top_k} relevant chunks")
    docs = store.similarity_search(query, k=s.top_k)
    pages = ", ".join(str(d.metadata.get("page_label", "?")) for d in docs)
    log(f"Retrieved {len(docs)} chunks (pages: {pages})")

    log(f"Generating answer with {s.chat_model}")
    response = get_llm().chat.completions.create(
        model=s.chat_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT.format(context=build_context(docs))},
            {"role": "user", "content": query},
        ],
    )
    log("Answer generated")
    return {
        "answer": response.choices[0].message.content,
        "sources": [
            {
                "source": d.metadata.get("source"),
                "page": d.metadata.get("page_label"),
                "snippet": d.page_content[:200],
            }
            for d in docs
        ],
    }
