
import uuid
import re
import sys

from pathlib import Path


# ==========================================
# Project Configuration
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.pdf_processor import extract_pdf_text


# ==========================================
# Chunking Configuration
# ==========================================

CHUNK_SIZE = 300
CHUNK_OVERLAP = 40

_TOKENIZER = None


# ==========================================
# Noise Detection
# ==========================================

# شماره صفحه‌های مستقل مانند:
# ( صفحه1 )
# ( صفحه45 )
# ( صفحه22 )

PAGE_NUMBER_PATTERN = re.compile(
    r"^\s*[\(\[\（]?\s*صفحه\s*\d+\s*[\)\]\）]?\s*$"
)


def is_page_number_noise(text):
    """
    تشخیص خطوطی که فقط شامل شماره صفحه هستند.

    این تابع عنوان‌های کوتاه و متن‌های معنادار را حذف نمی‌کند.
    """

    return bool(PAGE_NUMBER_PATTERN.fullmatch(text.strip()))


def clean_page_text(text):
    """
    حذف خطوط مستقل شماره صفحه از متن استخراج‌شده.

    متن اصلی PDF تغییر نمی‌کند.
    فقط ورودی مرحله Chunking پاک‌سازی می‌شود.
    """

    cleaned_lines = []

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        if is_page_number_noise(line):
            continue

        cleaned_lines.append(line)

    return "\n".join(cleaned_lines).strip()


# ==========================================
# Semantic Section Detection
# ==========================================

PERSIAN_SECTION_LABELS = (
    "الف|ب|پ|ت|ث|ج|چ|ح|خ|د|ذ|ر|ز|ژ|"
    "س|ش|ص|ض|ط|ظ|ع|غ|ف|ق|ک|گ|ل|م|ن|و|ه|ی"
)

SECTION_PATTERN = re.compile(
    rf"^\s*[:：]?\s*({PERSIAN_SECTION_LABELS})"
    rf"\s*[ـ\-–]\s*(.{{2,100}}?)\s*[:：]?\s*$"
)


# ==========================================
# Load Tokenizer
# ==========================================

def get_tokenizer():
    """
    دریافت Tokenizer از مدل Embedding پروژه.

    Import داخلی برای جلوگیری از Circular Import.
    """

    global _TOKENIZER

    if _TOKENIZER is None:

        print("\nLoading tokenizer...")

        from backend.embedding import load_embedding_model

        model = load_embedding_model()

        _TOKENIZER = model.tokenizer

        print("Tokenizer loaded successfully.")
        print("Tokenizer:", _TOKENIZER.__class__.__name__)

    return _TOKENIZER


# ==========================================
# Split Text into Semantic Sections
# ==========================================

def split_into_sections(text):
    """
    تقسیم متن صفحه به بخش‌های معنایی.

    در صورت تشخیص عنوان، متن بر اساس عنوان‌ها تقسیم می‌شود.
    در غیر این صورت، کل متن یک بخش در نظر گرفته می‌شود.
    """

    sections = []

    current_title = "متن صفحه"
    current_lines = []

    detected_heading = False

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        if is_page_number_noise(line):
            continue

        match = SECTION_PATTERN.match(line)

        if match:

            detected_heading = True

            if current_lines:

                sections.append({
                    "title": current_title,
                    "text": "\n".join(current_lines).strip()
                })

            current_title = match.group(2).strip()
            current_lines = []

        else:

            current_lines.append(line)

    if current_lines:

        sections.append({
            "title": current_title,
            "text": "\n".join(current_lines).strip()
        })

    if not detected_heading:

        clean_text = clean_page_text(text)

        if clean_text:

            return [{
                "title": "متن صفحه",
                "text": clean_text
            }]

    return sections


# ==========================================
# Split Text into Paragraphs
# ==========================================

def split_into_paragraphs(text):
    """
    تقسیم متن به پاراگراف‌های مستقل.
    """

    paragraphs = re.split(
        r"\n\s*\n+",
        text
    )

    return [
        paragraph.strip()
        for paragraph in paragraphs
        if paragraph.strip()
    ]


# ==========================================
# Count Tokens
# ==========================================

def count_tokens(tokenizer, text):
    """
    شمارش توکن‌ها بدون Truncation.
    """

    token_ids = tokenizer.encode(
        text,
        add_special_tokens=False
    )

    return len(token_ids)


# ==========================================
# Create Token-Based Chunks
# ==========================================

def create_section_chunks(
    section,
    tokenizer,
    source,
    page
):
    """
    تبدیل یک بخش معنایی به Chunkهای توکنی.

    حداکثر اندازه واقعی متن خروجی: 300 توکن
    هم‌پوشانی هدف: 40 توکن
    حفظ مرز بخش‌های معنایی
    """

    text = section["text"]

    if not text.strip():
        return []

    token_ids = tokenizer.encode(
        text,
        add_special_tokens=False
    )

    if not token_ids:
        return []

    chunks = []

    start = 0
    total_tokens = len(token_ids)

    while start < total_tokens:

        end = min(
            start + CHUNK_SIZE,
            total_tokens
        )

        chunk_text = ""
        actual_token_count = 0

        # ----------------------------------
        # Verify decoded text token count
        # ----------------------------------

        while end > start:

            chunk_token_ids = token_ids[start:end]

            candidate_text = tokenizer.decode(
                chunk_token_ids,
                skip_special_tokens=True
            ).strip()

            candidate_count = count_tokens(
                tokenizer,
                candidate_text
            )

            if (
                candidate_text
                and candidate_count <= CHUNK_SIZE
            ):

                chunk_text = candidate_text
                actual_token_count = candidate_count

                break

            end -= 1

        if end <= start:

            raise ValueError(
                f"Could not create a valid chunk: "
                f"{source}, page {page}, token position {start}"
            )

        # ----------------------------------
        # Store validated chunk
        # ----------------------------------

        chunks.append({

            "id": str(uuid.uuid4()),

            "text": chunk_text,

            "metadata": {
                "source": source,
                "page": page
            }

        })

        # ----------------------------------
        # Move to next chunk
        # ----------------------------------

        if end >= total_tokens:
            break

        next_start = end - CHUNK_OVERLAP

        start = max(
            start + 1,
            next_start
        )

    return chunks


# ==========================================
# Create Chunks
# ==========================================

def create_chunks(extracted_pages):
    """
    دریافت صفحات استخراج‌شده و تولید Chunk.

    شماره صفحه‌های مستقل پیش از Chunking حذف می‌شوند.

    خروجی سازگار با embedding.py:

    {
        "id": "...",
        "text": "...",
        "metadata": {
            "source": "...",
            "page": 1
        }
    }
    """

    chunks = []

    tokenizer = get_tokenizer()

    total_pages = len(extracted_pages)

    print("\nStarting semantic token-based chunking...")

    for page_index, page_data in enumerate(
        extracted_pages,
        start=1
    ):

        source = page_data["source"]
        page = page_data["page"]
        text = page_data["text"]

        if not text or not text.strip():
            continue

        # حذف شماره صفحه‌های مستقل
        cleaned_text = clean_page_text(text)

        if not cleaned_text:
            continue

        sections = split_into_sections(cleaned_text)

        page_chunk_count = 0

        for section in sections:

            section_chunks = create_section_chunks(
                section=section,
                tokenizer=tokenizer,
                source=source,
                page=page
            )

            chunks.extend(section_chunks)

            page_chunk_count += len(section_chunks)

        print(
            f"Processed page {page_index}/{total_pages} "
            f"| Source: {source} "
            f"| Page: {page} "
            f"| Sections: {len(sections)} "
            f"| Chunks: {page_chunk_count}"
        )

    return chunks


# ==========================================
# Main Execution
# ==========================================

def main():

    print("=" * 65)

    print("RESEARCHCENTER AI - SEMANTIC CHUNKING ENGINE")

    print("=" * 65)

    # --------------------------------------
    # 1. Extract PDF pages
    # --------------------------------------

    print("\n[1] Extracting PDF documents...")

    pages = extract_pdf_text()

    print("\nExtracted pages:", len(pages))

    if not pages:

        print("No pages extracted.")

        return

    # --------------------------------------
    # 2. Load Tokenizer
    # --------------------------------------

    print("\n[2] Loading tokenizer...")

    tokenizer = get_tokenizer()

    print("Chunk size:", CHUNK_SIZE, "tokens")

    print("Chunk overlap:", CHUNK_OVERLAP, "tokens")

    # --------------------------------------
    # 3. Create Chunks
    # --------------------------------------

    print("\n[3] Creating semantic chunks...")

    chunks = create_chunks(pages)

    # --------------------------------------
    # 4. Chunking Report
    # --------------------------------------

    print("\n[4] CHUNKING REPORT")

    print("-" * 65)

    print("Total pages:", len(pages))

    print("Total chunks:", len(chunks))

    if not chunks:

        print("No chunks generated.")

        return

    token_counts = [
        count_tokens(tokenizer, chunk["text"])
        for chunk in chunks
    ]

    word_counts = [
        len(chunk["text"].split())
        for chunk in chunks
    ]

    print(
        "Average tokens per chunk:",
        round(sum(token_counts) / len(token_counts), 2)
    )

    print("Maximum tokens:", max(token_counts))

    print("Minimum tokens:", min(token_counts))

    print(
        "Average words per chunk:",
        round(sum(word_counts) / len(word_counts), 2)
    )

    print("Maximum words:", max(word_counts))

    print("Minimum words:", min(word_counts))

    # --------------------------------------
    # 5. Validate Chunk Size
    # --------------------------------------

    oversized = [

        (chunk, token_count)

        for chunk, token_count in zip(
            chunks,
            token_counts
        )

        if token_count > CHUNK_SIZE

    ]

    print("\nOversized chunks:", len(oversized))

    # --------------------------------------
    # 6. Validate Metadata
    # --------------------------------------

    invalid_metadata = [

        chunk

        for chunk in chunks

        if (
            not chunk["id"]
            or not chunk["metadata"].get("source")
            or not isinstance(chunk["metadata"].get("page"), int)
        )

    ]

    print("Invalid metadata:", len(invalid_metadata))

    # --------------------------------------
    # 7. Validate IDs
    # --------------------------------------

    ids = [
        chunk["id"]
        for chunk in chunks
    ]

    duplicate_ids = len(ids) - len(set(ids))

    print("Duplicate IDs:", duplicate_ids)

    # --------------------------------------
    # 8. Show Validation Errors
    # --------------------------------------

    if oversized:

        print("\nOversized chunk samples:")

        for chunk, token_count in oversized[:5]:

            print(
                f"Source: {chunk['metadata']['source']} "
                f"| Page: {chunk['metadata']['page']} "
                f"| Tokens: {token_count}"
            )

    if invalid_metadata:

        print("\nInvalid metadata samples:")

        for chunk in invalid_metadata[:5]:

            print(chunk)

    # --------------------------------------
    # 9. Sample Chunks
    # --------------------------------------

    print("\n" + "=" * 65)

    print("SAMPLE CHUNKS")

    print("=" * 65)

    for index, chunk in enumerate(
        chunks[:3],
        start=1
    ):

        print(f"\nChunk {index}")

        print("ID:", chunk["id"])

        print("Source:", chunk["metadata"]["source"])

        print("Page:", chunk["metadata"]["page"])

        print(
            "Token count:",
            token_counts[index - 1]
        )

        print(
            "Word count:",
            len(chunk["text"].split())
        )

        print("Text:", chunk["text"][:400])

    # --------------------------------------
    # 10. Final Validation
    # --------------------------------------

    print("\n" + "=" * 65)

    if (
        oversized
        or invalid_metadata
        or duplicate_ids
    ):

        print("CHUNKING VALIDATION FAILED")

    else:

        print("CHUNKING VALIDATION SUCCESSFUL")

    print("CHUNKING COMPLETED")

    print("=" * 65)


# ==========================================
# Application Entry Point
# ==========================================

if __name__ == "__main__":

    main()
