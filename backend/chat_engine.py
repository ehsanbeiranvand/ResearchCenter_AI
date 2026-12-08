from pathlib import Path

from backend.llm_service import generate_llm_response, stream_llm_response
from backend.retrieval import search_documents


# ==========================================
# Configuration
# ==========================================

RETRIEVAL_TOP_K = 10
MAX_CONTEXT_DOCUMENTS = 3
HEADER_MAX_LENGTH = 200

DEBUG_FILE = (
    Path(__file__).resolve().parent.parent
    / "context_debug.txt"
)


# ==========================================
# Document Content Analysis
# ==========================================

def is_header_only_document(document):
    """
    Detect short attachment-heading pages,
    including common OCR errors.
    """

    text = document.get("text") or ""

    normalized = (
        text.replace("ي", "ی")
        .replace("ك", "ک")
        .replace("\n", " ")
        .strip()
    )

    if not normalized or len(normalized) > HEADER_MAX_LENGTH:
        return False

    compact = (
        normalized
        .replace(" ", "")
        .replace("‌", "")
    )

    has_competition_title = (
        "مسابقاترباتیک" in compact
        and "هوشمصنوعی" in compact
    )

    has_guide_word = (
        "راهنما" in compact
        or "راهنمای" in compact
    )

    has_attachment_marker = (
        "پیوست" in compact
        or "یوستپ" in compact
        or "پیو" in compact
    )

    return (
        has_competition_title
        and has_guide_word
        and has_attachment_marker
    )


# ==========================================
# Document Filtering
# ==========================================

def filter_relevant_documents(query, retrieved_documents):

    filtered_documents = [
        document
        for document in retrieved_documents
        if not is_header_only_document(document)
    ]

    if not filtered_documents:
        filtered_documents = retrieved_documents

    return filtered_documents[:MAX_CONTEXT_DOCUMENTS]


# ==========================================
# Context Builder
# ==========================================

def build_context(documents):

    context_parts = []

    for index, document in enumerate(documents, start=1):

        text = document.get("text") or ""
        source = document.get("source", "نامشخص")
        page = document.get("page", "نامشخص")

        context_parts.append(
            f"[سند {index}]\n"
            f"منبع: {source}\n"
            f"صفحه: {page}\n"
            f"متن:\n{text}"
        )

    return "\n\n".join(context_parts)


# ==========================================
# Shared Preparation (retrieval + context)
# ==========================================

def prepare_context(query):
    """Retrieve, filter, build context, write debug file.
    Returns (context, sources)."""

    retrieved_documents = search_documents(
        query,
        top_k=RETRIEVAL_TOP_K
    )

    selected_documents = filter_relevant_documents(
        query,
        retrieved_documents
    )

    context = build_context(selected_documents)

    DEBUG_FILE.write_text(
        context,
        encoding="utf-8"
    )

    sources = [
        {
            "source": document.get("source", "نامشخص"),
            "page": document.get("page", "نامشخص"),
        }
        for document in selected_documents
    ]

    return context, sources


# ==========================================
# Main Response Generator (non-streaming)
# ==========================================

def generate_response(query):

    context, sources = prepare_context(query)

    llm_result = generate_llm_response(
        user_message=query,
        context=context
    )

    if isinstance(llm_result, dict):

        success = bool(llm_result.get("success", False))
        assistant_response = llm_result.get("response", "")
        error = llm_result.get("error")

    else:

        success = True
        assistant_response = str(llm_result)
        error = None

    return {
        "success": success,
        "response": assistant_response,
        "sources": sources,
        "error": error,
    }


# ==========================================
# Streaming Response Generator
# ==========================================

def stream_response(query, sources_out=None):
    """Generator of text pieces.
    If sources_out is a list, the retrieved sources are
    put into it BEFORE the first piece is yielded."""

    context, sources = prepare_context(query)

    if sources_out is not None:
        sources_out.clear()
        sources_out.extend(sources)

    for piece in stream_llm_response(query, context):
        yield piece