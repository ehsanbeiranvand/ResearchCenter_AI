# Start ResearchCenter_AI Streamlit server
Set-Location $PSScriptRoot

# Disable embedding warmup on low-memory systems
$env:WARMUP_EMBEDDING = "0"

# Set ACCESS_CODE separately as an environment variable if required.

.\venv\Scripts\python.exe -m streamlit run frontend\app.py `
    --server.fileWatcherType none `
    --server.headless true `
    --server.address 0.0.0.0 `
    --server.port 8501
