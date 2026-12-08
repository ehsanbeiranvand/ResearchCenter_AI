"""
build_index.py
Rebuild the Chroma vector index from scratch:
PDF extraction -> chunking -> embedding (bge-m3) -> storage.

Run from the project root:
    python build_index.py
"""

import time
from collections import Counter

from backend.pdf_processor import extract_pdf_text
from backend.chunking import create_chunks
from backend.embedding import (
    load_embedding_model,
    analyze_token_lengths,
    generate_embeddings,
)
from backend.vector_store import (
    COLLECTION_NAME,
    get_vector_store,
    get_or_create_collection,
    store_embeddings,
    get_collection_info,
)


def main():
    start = time.time()

    print("=" * 60)
    print("BUILD INDEX")
    print("=" * 60)

    # 1. Extract pages (uses extracted_cache/, so this is fast)
    pages = extract_pdf_text()
    print("Extracted pages:", len(pages))
    if not pages:
        raise SystemExit("No pages extracted.")

    # 2. Chunk
    chunks = create_chunks(pages)
    print("Total chunks:", len(chunks))
    if not chunks:
        raise SystemExit("No chunks created.")

    per_file = Counter(c["metadata"]["source"] for c in chunks)
    print("\nChunks per file:")
    for name, count in sorted(per_file.items()):
        print(f"  {name}: {count}")

    # 3. Load model and check token lengths (no silent truncation)
    model = load_embedding_model()
    report = analyze_token_lengths(model, chunks)
    if report["oversized"] > 0:
        raise SystemExit(
            "Some chunks exceed the model token limit. Stopped."
        )

    # 4. Embed
    results = generate_embeddings(model, chunks)

    # 5. Reset the old collection (old dimension was 384) and store
    client = get_vector_store()
    try:
        client.delete_collection(COLLECTION_NAME)
        print("\nOld collection deleted.")
    except Exception:
        print("\nNo old collection to delete.")

    collection = get_or_create_collection(client)
    total = store_embeddings(collection, results)
    get_collection_info(collection)

    minutes = (time.time() - start) / 60
    print(f"\nDONE. {total} chunks stored in {minutes:.1f} minutes.")


if __name__ == "__main__":
    main()