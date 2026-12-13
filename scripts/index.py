"""Index a PDF into Qdrant.

Usage: python -m scripts.index data/your.pdf
"""
import argparse
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_qdrant import QdrantVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Index a PDF into Qdrant")
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()

    s = get_settings()
    docs = PyPDFLoader(file_path=str(args.pdf)).load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=s.chunk_size, chunk_overlap=s.chunk_overlap)
    chunks = splitter.split_documents(docs)

    QdrantVectorStore.from_documents(
        documents=chunks,
        embedding=GoogleGenerativeAIEmbeddings(model=s.embedding_model, google_api_key=s.google_api_key),
        url=s.qdrant_url,
        collection_name=s.qdrant_collection,
    )
    print(f"Indexed {len(chunks)} chunks from {args.pdf.name} into '{s.qdrant_collection}'")


if __name__ == "__main__":
    main()
