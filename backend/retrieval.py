from pathlib import Path

import chromadb

from backend.embedding import load_embedding_model


# ==========================================
# Project Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

VECTOR_DB_DIR = BASE_DIR / "vector_db"

COLLECTION_NAME = "research_center_documents"

DEFAULT_TOP_K = 5

EXPECTED_DIMENSION = 1024


# ==========================================
# Model Management
# ==========================================

_embedding_model = None


def get_embedding_model():
    """
    Load the embedding model once and reuse it.
    """

    global _embedding_model

    if _embedding_model is None:
        _embedding_model = load_embedding_model()

    return _embedding_model


# ==========================================
# ChromaDB Connection (Read Only)
# ==========================================

_collection = None


def get_existing_collection():
    """
    Connect to the existing ChromaDB collection (once) and reuse it.

    This function does not create a new collection.
    """

    global _collection

    if _collection is not None:
        return _collection

    if not VECTOR_DB_DIR.exists():
        raise FileNotFoundError(
            f"Vector database not found: {VECTOR_DB_DIR}"
        )

    client = chromadb.PersistentClient(
        path=str(VECTOR_DB_DIR)
    )

    _collection = client.get_collection(
        name=COLLECTION_NAME
    )

    return _collection


# ==========================================
# Query Embedding
# ==========================================

def create_query_embedding(query, model):
    """
    Convert user query into a normalized embedding.
    """

    embedding = model.encode(
        [query],
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    if embedding.shape != (1, EXPECTED_DIMENSION):
        raise ValueError(
            f"Invalid query embedding shape: {embedding.shape}"
        )

    return embedding[0].tolist()


# ==========================================
# Warm-up
# ==========================================

def warmup_retrieval():
    """
    Load the embedding model, open the collection and run one dummy
    search so the first real question is not slow. True means success.
    """

    try:
        search_documents("آزمایش", top_k=1)
        return True
    except Exception as error:
        print("Retrieval warm-up failed:", repr(error), flush=True)
        return False


# ==========================================
# Semantic Retrieval
# ==========================================

def search_documents(
    query,
    top_k=DEFAULT_TOP_K
):
    """
    Search existing documents using semantic similarity.

    No documents or embeddings are written to ChromaDB.
    """

    if not isinstance(query, str):
        raise TypeError("Query must be a string.")

    query = query.strip()

    if not query:
        raise ValueError("Query cannot be empty.")

    if not isinstance(top_k, int) or top_k < 1:
        raise ValueError("top_k must be a positive integer.")

    # 1. Load embedding model
    model = get_embedding_model()

    # 2. Convert query into vector
    query_embedding = create_query_embedding(
        query,
        model
    )

    # 3. Connect to existing collection
    collection = get_existing_collection()

    total_records = collection.count()

    if total_records == 0:
        return []

    # 4. Search in ChromaDB
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, total_records),
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    # 5. Prepare results
    retrieved_documents = []

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances
    ):

        retrieved_documents.append({
            "text": document,
            "source": metadata.get("source"),
            "page": metadata.get("page"),
            "distance": float(distance)
        })

    return retrieved_documents


# ==========================================
# Test Execution
# ==========================================

def main():

    print("=" * 55)
    print("RESEARCHCENTER AI - RETRIEVAL TEST")
    print("=" * 55)

    query = "تمام دانش آموزان دوره های اول و دوم متوسطه می توانند به صورت انفرادی یا تیم 2 یا 3 نفره ثبت نام کنند"

    print("\nUser Query:")
    print(query)

    results = search_documents(
        query=query,
        top_k=5
    )

    print("\nRetrieved Documents:", len(results))

    for index, result in enumerate(results, start=1):

        print("\n" + "-" * 55)

        print(f"Result: {index}")
        print(f"Source: {result['source']}")
        print(f"Page: {result['page']}")
        print(f"Distance: {result['distance']:.4f}")

        print("\nText:")
        print(result["text"][:700])

    print("\n" + "=" * 55)
    print("RETRIEVAL TEST COMPLETED")
    print("=" * 55)


if __name__ == "__main__":
    main()