import sys
import pymupdf
import chromadb
from backend.embedding import load_embedding_model

COLLECTION = "research_center_documents"
NAMES = ["elecells", "necreal"]


def extract_names(page):
    names = []
    for t in page.find_tables().tables:
        rows = t.extract()
        head = " ".join((c or "") for r in rows[:2] for c in r)[::-1]
        if "گرایش" not in head.replace(" ", ""):
            continue
        for row in rows:
            cells = [(c or "").replace("\n", " ")[::-1].strip() for c in row]
            cells = [c for c in cells if c][::-1]
            if len(cells) >= 4 and cells[0].isdigit():
                names.append(cells[1])
    return names


def build_text(name, names):
    body = "\n".join(f"ردیف {i}: گرایش: {n}" for i, n in enumerate(names, 1))
    return (f"جدول گرایش‌های مسابقات {name}.pdf (هر ردیف یک گرایش رسمی است):\n" + body)


items = []
with open("table_preview2.txt", "w", encoding="utf-8") as f:
    for name in NAMES:
        page = pymupdf.open(f"documents/{name}.pdf")[1]
        names = extract_names(page)
        text = build_text(name, names)
        f.write(f"=== {name} | rows={len(names)}\n{text}\n\n")
        if names:
            items.append((name, text))

print("preview written: table_preview2.txt | chunks:", len(items))

if "--apply" in sys.argv:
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