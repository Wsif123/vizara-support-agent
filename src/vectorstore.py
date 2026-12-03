from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions

CHROMA_DIR = Path(__file__).parent.parent / "chroma_db"

_client = None
_embedding_function = None


def get_client():
    """Return one shared Chroma client for the whole process.

    Chroma's PersistentClient keeps its own SQLite/HNSW handles. Creating a
    new instance per caller (as the old retriever/ingest code did) risks lock
    contention and leaks file handles, so everything goes through here.
    """
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(
            path=str(CHROMA_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
    return _client


def get_embedding_function():
    """Return one shared ONNX embedding function for the whole process.

    A new DefaultEmbeddingFunction loads another ~105 MB ONNX session. Ingest
    and query used to create separate instances, which doubled the footprint
    on a 512 MB instance and pushed the process into OOM.
    """
    global _embedding_function
    if _embedding_function is None:
        _embedding_function = embedding_functions.DefaultEmbeddingFunction()
    return _embedding_function
