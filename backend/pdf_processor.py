"""
استخراج متن از PDFها (نسخه‌ی اصلاح‌شده)

تغییرات نسبت به نسخه‌ی قبل:
1. صفحه‌های بدون لایه‌ی متنی (مثل stars.pdf که اسکن است) با OCR فارسی خوانده می‌شوند.
   در نسخه‌ی قبل این سند کاملاً از ایندکس بیرون مانده بود.
2. متن هر صفحه نرمال‌سازی می‌شود (ی/ک عربی، کشیده، فاصله‌ی قبل از نقطه، ...).
3. نتیجه روی دیسک cache می‌شود تا OCR فقط یک بار اجرا شود.
4. کد آزمایشی biotech.pdf حذف شد.

نصب لازم برای OCR:
    pip install pytesseract pillow
    نصب Tesseract و داده‌ی زبان فارسی (fas.traineddata)
    اگر داده‌ی fas در مسیر پیش‌فرض نیست، متغیر محیطی TESSDATA_DIR را بگذارید.
"""

import hashlib
import io
import json
import os
import re
from pathlib import Path

import pymupdf

BASE_DIR = Path(__file__).resolve().parent.parent
DOCUMENTS_DIR = BASE_DIR / "documents"
CACHE_DIR = BASE_DIR / "extracted_cache"

# صفحه‌ای که لایه‌ی متنی‌اش کمتر از این تعداد حرف دارد، اسکن فرض می‌شود
MIN_TEXT_CHARS = 30

OCR_DPI = 300
OCR_LANG = "fas"
OCR_PSM = 6  # 4 یا 6؛ روی صفحه‌های جدول‌دار psm 6 بهتر بود
TESSDATA_DIR = os.environ.get("TESSDATA_DIR")

# FORCE_OCR=1: حتی صفحه‌های دارای لایه‌ی متنی را هم با OCR بخوان (کندتر، ولی متن تمیزتر)
FORCE_OCR = os.environ.get("FORCE_OCR") == "1"

CACHE_VERSION = 2  # با تغییر منطق نرمال‌سازی یا OCR این عدد را زیاد کنید


# ==========================================
# Normalization
# ==========================================

_ARABIC_MAP = str.maketrans({"ي": "ی", "ك": "ک", "ى": "ی", "ۀ": "ه", "ـ": ""})
_PERSIAN_LETTER = re.compile(r"[\u0600-\u06FF]")
_ZW_JUNK = re.compile(r"[\u200b\u200d\u200e\u200f\u202a-\u202e\ufeff]")


def normalize_text(text, from_ocr=False):
    text = text.translate(_ARABIC_MAP)
    text = _ZW_JUNK.sub("", text)  # ZWNJ (\u200c) عمداً نگه داشته می‌شود

    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            continue

        # فاصله‌ی اضافه قبل از نقطه‌گذاری:  "جنبه .های" -> "جنبه‌های" نیست،
        # ولی "کلمه ." و "کلمه ," را درست می‌کند
        line = re.sub(r"\s+([.,;:!؟،؛])(?=\s|$)", r"\1", line)

        # "جنبه .های" -> "جنبه‌های"
        line = re.sub(r"\s\.(ها|های|ای|ی|تر|ترین)(?=\s|$)", "\u200c\\1", line)

        if from_ocr:
            # Tesseract گاهی «،» را » می‌خواند
            if "«" not in line:
                line = line.replace("»", "،")
            # حذف خطوط زباله (جدول‌ها و مهر): کمتر از نیمی حرف فارسی/لاتین
            letters = len(re.findall(r"[\u0600-\u06FFA-Za-z]", line))
            if len(line) <= 3 or letters / max(len(line), 1) < 0.5:
                continue

        lines.append(line)

    return "\n".join(lines).strip()


# ==========================================
# OCR
# ==========================================

def _ocr_page(page):
    import pytesseract
    from PIL import Image

    pix = page.get_pixmap(dpi=OCR_DPI)
    image = Image.open(io.BytesIO(pix.tobytes("png"))).convert("L")

    config = f"--psm {OCR_PSM}"
    if TESSDATA_DIR:
        config += f" --tessdata-dir {TESSDATA_DIR}"

    return pytesseract.image_to_string(image, lang=OCR_LANG, config=config)


# ==========================================
# Cache
# ==========================================

def _file_fingerprint(pdf_path):
    stat = pdf_path.stat()
    raw = f"{CACHE_VERSION}|{pdf_path.name}|{stat.st_size}|{int(stat.st_mtime)}"
    return hashlib.md5(raw.encode()).hexdigest()


def _load_cache(pdf_path):
    cache_file = CACHE_DIR / f"{pdf_path.stem}.json"
    if not cache_file.exists():
        return None
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
    except Exception:
        return None
    if data.get("fingerprint") != _file_fingerprint(pdf_path):
        return None
    return data["pages"]


def _save_cache(pdf_path, pages):
    CACHE_DIR.mkdir(exist_ok=True)
    cache_file = CACHE_DIR / f"{pdf_path.stem}.json"
    cache_file.write_text(
        json.dumps(
            {"fingerprint": _file_fingerprint(pdf_path), "pages": pages},
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )


# ==========================================
# Main extraction
# ==========================================

def extract_pdf_text(only_files=None, max_pages=None, use_cache=True):
    """
    خروجی: لیستی از {"source", "page", "text", "method"}
    method یکی از "text" یا "ocr" است.

    only_files و max_pages فقط برای آزمایش سریع‌اند.
    """

    if not DOCUMENTS_DIR.exists():
        raise FileNotFoundError(f"Documents folder not found: {DOCUMENTS_DIR}")

    pdf_files = sorted(DOCUMENTS_DIR.glob("*.pdf"))
    if only_files:
        pdf_files = [p for p in pdf_files if p.name in only_files]

    if not pdf_files:
        print("No PDF files found.")
        return []

    extracted_pages = []

    for pdf_path in pdf_files:
        print(f"\nProcessing: {pdf_path.name}")

        cached = _load_cache(pdf_path) if (use_cache and not max_pages) else None
        if cached is not None:
            print(f"  loaded from cache ({len(cached)} pages)")
            extracted_pages.extend(cached)
            continue

        pdf_pages = []
        ocr_count = 0

        try:
            with pymupdf.open(pdf_path) as pdf:
                for page_index, page in enumerate(pdf):
                    if max_pages and page_index >= max_pages:
                        break

                    raw = page.get_text("text").strip()
                    method = "text"
                    from_ocr = False

                    if FORCE_OCR or len(raw) < MIN_TEXT_CHARS:
                        raw = _ocr_page(page)
                        method = "ocr"
                        from_ocr = True
                        ocr_count += 1

                    text = normalize_text(raw, from_ocr=from_ocr)

                    if text:
                        pdf_pages.append({
                            "source": pdf_path.name,
                            "page": page_index + 1,
                            "text": text,
                            "method": method,
                        })
        except Exception as error:
            print(f"Error processing {pdf_path.name}: {error}")
            continue

        print(f"  pages kept: {len(pdf_pages)} | OCR pages: {ocr_count}")

        if use_cache and not max_pages:
            _save_cache(pdf_path, pdf_pages)

        extracted_pages.extend(pdf_pages)

    print(f"\nTotal extracted pages: {len(extracted_pages)}")
    return extracted_pages


if __name__ == "__main__":
    pages = extract_pdf_text()
    for item in pages[:3]:
        print("\n" + "=" * 60)
        print(item["source"], "| page", item["page"], "|", item["method"])
        print(item["text"][:400])