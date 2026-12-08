# ResearchCenter_AI
### Persian Document Intelligence | RAG-based Question Answering System

**ResearchCenter_AI** is a Persian-language document question-answering application built with Retrieval-Augmented Generation (RAG). It helps users search and ask questions about Persian educational and research documents, including materials related to student research competitions and festivals.

The application retrieves relevant passages from a local document collection and uses a language model to generate answers grounded in the retrieved context.

## Features

- Persian-language question answering
- Retrieval-Augmented Generation (RAG) architecture
- PDF text extraction and OCR support
- Semantic search using multilingual embeddings
- Persistent vector storage with ChromaDB
- Local language model inference through Ollama
- Streaming responses through a Streamlit interface
- Optional access-code protection using an environment variable
- Dedicated scripts for building and updating the document index

## Architecture

```mermaid
flowchart TD
    A[User Question] --> B[Streamlit Interface]
    B --> C[Embedding Model]
    C --> D[ChromaDB Vector Search]
    D --> E[Relevant Document Chunks]
    E --> F[Context Preparation]
    F --> G[Ollama - Qwen 2.5 3B]
    G --> H[Streaming Answer]
    H --> B
```

### Technology Stack

| Component | Technology |
|---|---|
| User Interface | Streamlit |
| LLM Runtime | Ollama |
| Language Model | Qwen 2.5 3B |
| Embedding Model | BAAI/bge-m3 |
| Vector Database | ChromaDB |
| PDF Processing | PyMuPDF |
| OCR | Tesseract |
| Machine Learning | PyTorch, Sentence Transformers |
| Language | Python |

## Retrieval Evaluation

The retrieval component was evaluated using a set of 36 questions.

| Metric | Result |
|---|---:|
| Hit@1 | 20 / 36 |
| Hit@3 | 28 / 36 |
| Hit@5 | 28 / 36 |
| Hit@10 | 31 / 36 |
| Mean Reciprocal Rank (MRR) | 0.668 |

These results measure document retrieval performance, not the factual accuracy of the generated answers.

## Project Configuration

| Setting | Value |
|---|---|
| Embedding Model | `BAAI/bge-m3` |
| Embedding Dimension | 1024 |
| Vector Collection | `research_center_documents` |
| Vector Database | ChromaDB |
| LLM | `qwen2.5:3b` |
| Retrieval Top-K | 10 |
| Maximum Context Documents | 3 |
| Chunk Size | 300 |
| Chunk Overlap | 40 |

## Project Structure

```text
ResearchCenter_AI/
├── backend/
│   ├── chat_engine.py
│   ├── chunking.py
│   ├── embedding.py
│   ├── llm_service.py
│   ├── pdf_processor.py
│   ├── retrieval.py
│   ├── serving.py
│   └── vector_store.py
├── frontend/
│   └── app.py
├── build_index.py
├── add_table_chunks.py
├── fix_two_tables.py
├── requirements.txt
├── start_server.ps1
├── SERVER_SETUP.md
└── README.md
```

## Requirements

- Python 3.10
- Ollama
- Git
- Tesseract OCR
- Sufficient RAM for the embedding and language models

The application uses local model inference. Performance depends on the available hardware.

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/ehsanbeiranvand/ResearchCenter_AI.git
cd ResearchCenter_AI
```

### 2. Create a virtual environment

**Windows PowerShell:**

```powershell
py -3.10 -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install Python dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Install and prepare Ollama

Install Ollama, then download the required model:

```powershell
ollama pull qwen2.5:3b
```

Make sure the Ollama service is running before starting the application.

### 5. Prepare the document collection

Place your own authorized PDF documents in the `documents/` directory.

The original project documents and prebuilt vector database are not included in this public repository.

### 6. Build the vector index

```powershell
python build_index.py
```

The project also includes scripts for adding and correcting table-related chunks:

```powershell
python add_table_chunks.py --apply
python fix_two_tables.py --apply
```

These scripts are intended for the corresponding document collection and indexing workflow.

### 7. Run the application

```powershell
streamlit run frontend/app.py --server.fileWatcherType none
```

Alternatively, on Windows:

```powershell
.\start_server.ps1
```

Open the local Streamlit URL displayed in the terminal.

## Configuration and Access Protection

An optional access code can be configured through the `ACCESS_CODE` environment variable.

For example, in PowerShell:

```powershell
$env:ACCESS_CODE = "your-private-access-code"
```

The access code is not stored in the source code.

Embedding warmup can also be controlled through:

```powershell
$env:WARMUP_EMBEDDING = "0"
```

## Limitations

- Response time depends on CPU, RAM, and local model performance.
- The application requires a compatible local Ollama installation.
- The public repository does not contain the original PDF documents or the prebuilt vector database.
- Users must provide their own authorized documents and build the index.
- Retrieval evaluation results do not guarantee correctness for every generated answer.
- This project is a practical MVP and demonstration, not a production-ready multi-user service.

## Future Improvements

Potential areas for further development include:

- Improved inference performance
- Multi-user request management
- Conversation history
- More comprehensive answer evaluation
- Production deployment and monitoring

## فارسی

### دستیار هوشمند اسناد فارسی مرکز تحقیقات

این پروژه یک سامانه پرسش‌وپاسخ مبتنی بر معماری **RAG (تولید تقویت‌شده با بازیابی)** است که با هدف جست‌وجو و استخراج اطلاعات از اسناد فارسی مسابقات و جشنواره‌های پژوهش‌سراهای دانش‌آموزی توسعه داده شده است.

کاربر سؤال خود را به زبان فارسی وارد می‌کند. سامانه ابتدا بخش‌های مرتبط اسناد را با استفاده از مدل embedding و پایگاه داده برداری بازیابی می‌کند و سپس با کمک مدل زبانی محلی، پاسخ را بر اساس محتوای بازیابی‌شده تولید می‌کند.

**قابلیت‌های اصلی:**
- پرسش‌وپاسخ فارسی روی اسناد PDF
- جست‌وجوی معنایی با مدل BAAI/bge-m3
- ذخیره و بازیابی بردارها با ChromaDB
- پردازش PDF و پشتیبانی از OCR
- تولید پاسخ با مدل Qwen 2.5 3B از طریق Ollama
- نمایش تدریجی پاسخ در رابط Streamlit
- امکان تعریف کد دسترسی اختیاری

**وضعیت پروژه:** نسخه MVP قابل اجرا با هدف نمایش عملی کاربرد معماری RAG در پردازش و بازیابی اسناد فارسی.

---

## License

Choose and add an appropriate open-source license before redistributing this project. Ensure you have permission to publish all included source code and related materials.