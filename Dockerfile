# Gift Idea Engine — API + frontend for Hugging Face Spaces
# One container serves FastAPI (/recommend, /health) and static frontend at /

FROM python:3.11-slim

WORKDIR /app

# System deps for building wheels (e.g. sentence-transformers, chromadb)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Full app: backend, frontend, and at runtime add shrunk_chroma_db/ + data/ via HF assets
COPY . .

EXPOSE 7860

# HF Spaces use port 7860 by default; support PORT if set
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-7860}
