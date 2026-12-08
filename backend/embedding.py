
import sys
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

from backend.pdf_processor import extract_pdf_text
from backend.chunking import create_chunks


# ==========================================
# Project Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


# ==========================================
# Embedding Configuration
# ==========================================

MODEL_NAME = "BAAI/bge-m3"
EXPECTED_DIMENSION = 1024
MAX_SEQUENCE_LENGTH = 512



DEVICE = "cpu"

BATCH_SIZE = 8






# ==========================================
# Model Loading
# ==========================================

def load_embedding_model():

    print("\n[1] Loading Embedding Model...")

    model = SentenceTransformer(
        MODEL_NAME,
        device=DEVICE
    )

    # Set verified architectural sequence limit
    model.max_seq_length = MAX_SEQUENCE_LENGTH

    dimension = model.get_embedding_dimension()

    print("Model:", MODEL_NAME)
    print("Device:", DEVICE)
    print("Embedding Dimension:", dimension)
    print("Maximum Sequence Length:", model.max_seq_length)

    if dimension != EXPECTED_DIMENSION:
        raise ValueError(
            f"Unexpected embedding dimension: {dimension}"
        )

    if model.max_seq_length != MAX_SEQUENCE_LENGTH:
        raise ValueError(
            "Model sequence length configuration failed."
        )

    return model


# ==========================================
# Token Length Analysis
# ==========================================

def analyze_token_lengths(model, chunks):

    print("\n[2] Analyzing Chunk Token Lengths...")

    max_length = model.max_seq_length

    token_counts = []

    for chunk in chunks:

        tokens = model.tokenizer(
            chunk["text"],
            add_special_tokens=True,
            truncation=False
        )

        token_counts.append(len(tokens["input_ids"]))

    oversized = [
        count for count in token_counts
        if count > max_length
    ]

    print("Total Chunks:", len(chunks))
    print("Maximum Model Length:", max_length)
    print("Longest Chunk (tokens):", max(token_counts))
    print(
        "Average Tokens:",
        round(sum(token_counts) / len(token_counts), 2)
    )

    print("Chunks Within Limit:", len(chunks) - len(oversized))
    print("Chunks Exceeding Model Limit:", len(oversized))

    return {
        "total": len(chunks),
        "oversized": len(oversized),
        "max_tokens": max(token_counts),
        "average_tokens": sum(token_counts) / len(token_counts)
    }


# ==========================================
# Embedding Generation
# ==========================================

def generate_embeddings(model, chunks):

    if not chunks:
        raise ValueError("No chunks received.")

    print("\n[3] Generating Embeddings...")

    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    embeddings = model.encode(
        texts,
        batch_size=BATCH_SIZE,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    if embeddings.shape != (
        len(chunks),
        EXPECTED_DIMENSION
    ):
        raise ValueError(
            f"Invalid embedding shape: {embeddings.shape}"
        )

    results = []

    for chunk, vector in zip(chunks, embeddings):

        results.append({
            "id": chunk["id"],
            "text": chunk["text"],
            "metadata": chunk["metadata"],
            "embedding": vector.tolist()
        })

    print("\nEmbedding Generation Completed")

    print("Total Embeddings:", len(results))
    print("Vector Dimensions:", embeddings.shape[1])
    print("Data Type:", embeddings.dtype)

    return results


# ==========================================
# Main Execution
# ==========================================

def main():

    print("=" * 60)
    print("RESEARCHCENTER AI - EMBEDDING ENGINE")
    print("=" * 60)

    # Load model

    model = load_embedding_model()

    # Extract PDF pages

    print("\nExtracting PDF documents...")

    pages = extract_pdf_text()

    print("Extracted Pages:", len(pages))

    if not pages:
        raise ValueError("No PDF pages extracted.")

    # Create chunks

    print("\nCreating Chunks...")

    chunks = create_chunks(pages)

    print("Total Chunks:", len(chunks))

    if not chunks:
        raise ValueError("No chunks generated.")

    # Analyze token lengths

    report = analyze_token_lengths(
        model,
        chunks
    )

    # Prevent silent truncation

    if report["oversized"] > 0:

        print("\nWARNING:")

        print(
            "Some chunks exceed the model token limit."
        )

        print(
            "Embedding generation stopped to prevent "
            "silent information loss."
        )

        return

    # Generate embeddings

    embeddings = generate_embeddings(
        model,
        chunks
    )

    print("\n" + "=" * 60)
    print("EMBEDDING ENGINE COMPLETED")
    print("=" * 60)


# ==========================================
# Application Entry Point
# ==========================================

if __name__ == "__main__":
    main()
