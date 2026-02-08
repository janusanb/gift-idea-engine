# Deploying Gift Idea Engine to Hugging Face Spaces

This guide covers deploying the **backend and ML pipeline** (recommendation engine) as a **Streamlit app** on [Hugging Face Spaces](https://huggingface.co/spaces).

## What gets deployed

- **Streamlit UI** (`app.py`): form for recipient, occasion, budget, hobbies, pain points, vibe → “Get recommendations”
- **Same logic as the FastAPI backend**: `get_recommendations()` from `backend/recommend.py` (Gemini intent extraction → Chroma retrieval → Gemini ranking)
- **Embeddings**: sentence-transformers (e.g. `all-MiniLM-L6-v2`) and Chroma vector store

## Prerequisites

1. **Google Gemini API key**  
   [Create one](https://makersuite.google.com/app/apikey). Required for intent extraction and recommendation generation.

2. **Pre-built Chroma DB and processed data**  
   The Space needs either the full store or the **shrunk** one (recommended):
   - **Recommended:** `shrunk_chroma_db/` + `data/processed/products_shrunk.json` — build with `python scripts/shrink_products.py --strategy best --max-products 120000` (tune so `du -sh shrunk_chroma_db` is ~1GB).
   - **Alternative:** `chroma_db/` + `data/processed/products.json` (full DB; use Git LFS if large).

   Build these locally (see main [README](README.md)), then either:
   - Commit them to the Space repo (use [Git LFS](https://git-lfs.com/) if they are large), or
   - Upload `chroma_db/` and `data/processed/` in the Space’s “Files” tab.

## Option A: Streamlit SDK (if available when creating the Space)

1. Go to [huggingface.co/new-space](https://huggingface.co/new-space).
2. Choose **Streamlit** as the SDK.
3. Clone or upload this repo into the Space (so the root has `app.py`, `backend/`, `requirements.txt`, etc.).
4. Ensure the Space **README** has a YAML block like this at the top (HF reads this for config):

   ```yaml
   ---
   title: Gift Idea Engine
   sdk: streamlit
   sdk_version: "1.28.0"
   app_file: app.py
   ---
   ```

5. Add the API key as a **Secret**:
   - Space → **Settings** → **Repository secrets**
   - New secret: name `GEMINI_API_KEY`, value = your Gemini API key.

6. Add `shrunk_chroma_db/` and `data/processed/products_shrunk.json` (or the full pair) as above, then let the Space build and run.

## Option B: Docker SDK (recommended if Streamlit SDK is deprecated)

1. Go to [huggingface.co/new-space](https://huggingface.co/new-space).
2. Choose **Docker** as the SDK.
3. In the Space repo, use the Streamlit Dockerfile:
   - Copy `Dockerfile.streamlit` to `Dockerfile` in the Space root (or rename it), so the Space builds the Streamlit image.
4. Ensure the Space **README** has a YAML block like this at the top:

   ```yaml
   ---
   title: Gift Idea Engine
   sdk: docker
   app_port: 8501
   ---
   ```

5. Add the secret `GEMINI_API_KEY` as in Option A.
6. Add `shrunk_chroma_db/` and `data/processed/products_shrunk.json` (or the full pair) to the repo or via the Files tab.
7. Build and run. The container runs: `streamlit run app.py --server.port=8501 --server.address=0.0.0.0`.

## Secrets (required)

| Secret name        | Description                    |
|--------------------|--------------------------------|
| `GEMINI_API_KEY`   | Google Gemini API key (or use `GOOGLE_API_KEY`) |

Set under **Settings → Repository secrets**. The app reads `GEMINI_API_KEY` or `GOOGLE_API_KEY`.

## Files the Space must have

- `app.py` — Streamlit entrypoint
- `backend/` — `main.py`, `recommend.py`, `embeddings.py`, `prompts.py`, etc.
- `requirements.txt` — includes `streamlit`, `chromadb`, `sentence-transformers`, `google-genai`, etc.
- **Chroma DB** — either `shrunk_chroma_db/` (recommended; from `scripts/shrink_products.py`) or `chroma_db/`
- **Processed products** — either `data/processed/products_shrunk.json` (with shrunk DB) or `data/processed/products.json`

## Optional: Python version

To pin the Space to Python 3.11, add to the README YAML:

```yaml
python_version: "3.11"
```

## Troubleshooting

- **“Missing API key”**  
  Add `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in **Settings → Repository secrets**.

- **“Chroma DB not found”**  
  Ensure `shrunk_chroma_db/` or `chroma_db/` exists. For shrunk: run `python scripts/shrink_products.py` locally, then add `shrunk_chroma_db/` to the Space.

- **“Processed product data not found”**  
  Add `data/processed/products_shrunk.json` (when using shrunk DB) or `data/processed/products.json` to the Space.

- **Build timeout or OOM**  
  Installing `sentence-transformers` and `torch` can be heavy. If the Space has a hardware option, consider “CPU upgrade” or a GPU; otherwise reduce dataset size or use a smaller embedding model in `backend/embeddings.py`.
