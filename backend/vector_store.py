
from pathlib import Path

import chromadb


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

VECTOR_DB_DIR = PROJECT_ROOT / "vector_db"

COLLECTION_NAME = "research_center_documents"

EXPECTED_DIMENSION = 1024

STORAGE_BATCH_SIZE = 100


# ==========================================
# 1. Connect to Persistent ChromaDB
# ==========================================

def get_vector_store():

    VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(
        path=str(VECTOR_DB_DIR)
    )

    print("\nChromaDB connection established.")
    print("Database path:", VECTOR_DB_DIR)

    return client


# ==========================================
# 2. Get or Create Collection
# ==========================================

def get_or_create_collection(client):

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,

        metadata={
            "description": "Research Center Persian Knowledge Base",
            "hnsw:space": "cosine"
        }
    )

    print("\nCollection ready.")
    print("Collection name:", collection.name)

    return collection


# ==========================================
# 3. Validate Embeddings
# ==========================================

def validate_embeddings(results):

    if not results:
        raise ValueError("No embeddings received.")

    ids = set()

    for item in results:

        required_keys = {
            "id",
            "text",
            "metadata",
            "embedding"
        }

        if not required_keys.issubset(item):
            raise ValueError(
                f"Missing fields in embedding: {item.keys()}"
            )

        if item["id"] in ids:
            raise ValueError(
                f"Duplicate ID detected: {item['id']}"
            )

        ids.add(item["id"])

        if not item["text"].strip():
            raise ValueError("Empty document detected.")

        if len(item["embedding"]) != EXPECTED_DIMENSION:
            raise ValueError(
                f"Invalid vector dimension for {item['id']}"
            )

        if not item["metadata"].get("source"):
            raise ValueError("Missing source metadata.")

        if not isinstance(item["metadata"].get("page"), int):
            raise ValueError("Invalid page metadata.")

    print("\nEmbedding validation successful.")
    print("Validated records:", len(results))


# ==========================================
# 4. Store Embeddings in ChromaDB
# ==========================================

def store_embeddings(collection, results):

    validate_embeddings(results)

    total = len(results)

    print("\nStarting vector storage...")
    print("Total records:", total)

    for start in range(0, total, STORAGE_BATCH_SIZE):

        batch = results[
            start:start + STORAGE_BATCH_SIZE
        ]

        collection.upsert(
            ids=[
                item["id"]
                for item in batch
            ],

            documents=[
                item["text"]
                for item in batch
            ],

            metadatas=[
                item["metadata"]
                for item in batch
            ],

            embeddings=[
                item["embedding"]
                for item in batch
            ]
        )

        print(
            f"Stored: {min(start + len(batch), total)} / {total}"
        )

    print("\nVector storage completed.")

    return collection.count()


# ==========================================
# 5. Get Collection Information
# ==========================================

def get_collection_info(collection):

    count = collection.count()

    print("\n========== COLLECTION INFO ==========")

    print("Collection:", collection.name)
    print("Total records:", count)
    print("Database path:", VECTOR_DB_DIR)

    return {
        "name": collection.name,
        "count": count,
        "path": str(VECTOR_DB_DIR)
    }
