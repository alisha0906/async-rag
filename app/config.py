"""Central configuration, read from environment variables (and .env)."""
import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    google_api_key: str = ""
    redis_host: str = "localhost"
    redis_port: int = 6379
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "learning_rag"
    embedding_model: str = "gemini-embedding-001"
    chat_model: str = "gemini-2.5-flash"
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    top_k: int = 4
    chunk_size: int = 1000
    chunk_overlap: int = 200
    job_timeout: int = 120  # seconds a job may run
    result_ttl: int = 3600  # seconds a finished result is kept


@lru_cache
def get_settings() -> Settings:
    env = os.getenv
    return Settings(
        google_api_key=env("GOOGLE_API_KEY", ""),
        redis_host=env("REDIS_HOST", "localhost"),
        redis_port=int(env("REDIS_PORT", "6379")),
        qdrant_url=env("QDRANT_URL", "http://localhost:6333"),
        qdrant_collection=env("QDRANT_COLLECTION", "learning_rag"),
        embedding_model=env("EMBEDDING_MODEL", "gemini-embedding-001"),
        chat_model=env("CHAT_MODEL", "gemini-2.5-flash"),
        top_k=int(env("TOP_K", "4")),
        chunk_size=int(env("CHUNK_SIZE", "1000")),
        chunk_overlap=int(env("CHUNK_OVERLAP", "200")),
        job_timeout=int(env("JOB_TIMEOUT", "120")),
        result_ttl=int(env("RESULT_TTL", "3600")),
    )
