import sys
import pymupdf
import chromadb
from backend.embedding import load_embedding_model

COLLECTION = "research_center_documents"
FILES = ["biotech", "code", "ensani", "nano", "novin",
         "oloom", "plants", "robotics", "space", "elecells", "necreal"]
HOLD = {"elecells", "necreal"}  # شماره‌ها خراب بود؛ فقط پیش‌نمایش


def extract_rows(page):
    lines = []
    for t in page.find_tables().tables:
        rows = t.extract()
        head = " ".join((c or "") for r in rows[:2] for c in r)[::-1]
        if "گرایش" not in head.replace(" ", ""):
            continue
        for row in rows:
            cells = [(c or "").replace("\n", " ")[::-1].strip() for c in row]
            cells = [c for c in cells if c][::-1]
            if len(cells) >= 4 and cells[0].isdigit():
                lines.append(
                    f"ردیف {cells[0]}: گرایش: {cells[1]} | شرکت: {cells[2]} | {cells[-1]}"
                )
    return lines


def build_text(name, lines):
    return (f"جدول گرایش‌های مسابقات {name}.pdf (هر ردیف یک گرایش رسمی است):\n"
            + "\n".join(lines))


APPLY = "--apply" in sys.argv
items = []
with open("table_preview.txt", "w", encoding="utf-8") as f:
    for name in FILES:
        page = pymupdf.open(f"documents/{name}.pdf")[1]
        lines = extract_rows(page)
        f.write(f"=== {name} | rows={len(lines)} | {'HOLD' if name in HOLD else 'OK'}\n")
        f.write(build_text(name, lines) + "\n\n")
        if lines and name not in HOLD:
            items.append((name, build_text(name, lines)))

print("preview written: table_preview.txt | chunks to add:", len(items))

if APPLY:
    model = load_embedding_model()
    col = chromadb.PersistentClient(path="vector_db").get_collection(COLLECTION)
    embs = model.encode([t for _, t in items], normalize_embeddings=True).tolist()
    col.upsert(
        ids=[f"table_{n}_p2" for n, _ in items],
        documents=[t for _, t in items],
        embeddings=embs,
        metadatas=[{"source": f"{n}.pdf", "page": 2} for n, _ in items],
    )
    print("added/updated:", len(items), "| total now:", col.count())