---
name: Deploy API plus frontend single Space
overview: Make the existing HF Space serve the FastAPI backend (POST /recommend, GET /health) and the current frontend from the same origin, so the frontend can call the API with no CORS and one URL.
todos: []
isProject: false
---

# Deploy backend /recommend API with frontend on one HF Space

## Goal

- One Space URL serves both the **frontend** (existing [frontend/index.html](frontend/index.html), [frontend/app.js](frontend/app.js), [frontend/style.css](frontend/style.css)) and the **API** (POST `/recommend`, GET `/health`).
- Frontend keeps calling `${API_URL}/recommend`; when `API_URL` is `''` (same origin), it becomes `/recommend` with no CORS.

## Current state

- [backend/main.py](backend/main.py): FastAPI app with POST `/recommend`, GET `/health`, GET `/` (returns JSON). Uses `get_recommendations` from [backend/recommend.py](backend/recommend.py); [backend/embeddings.py](backend/embeddings.py) reads `CHROMA_DB_PATH` and `PROCESSED_DATA_PATH` from env.
- [frontend/app.js](frontend/app.js): `API_URL` is `''` when not on localhost, so it calls `/recommend` on the same origin.
- Space today runs Streamlit ([app.py](app.py)) via HF’s template. To expose the API + frontend, the Space must run **FastAPI** instead and serve static files.

## 1. FastAPI app: serve frontend and set Chroma paths

**File: [backend/main.py**](backend/main.py)

- **Set Chroma paths before importing recommend** (same as [app.py](app.py)): after `load_dotenv()`, compute repo root, if `shrunk_chroma_db` exists set `os.environ["CHROMA_DB_PATH"]` and `os.environ["PROCESSED_DATA_PATH"]` to the shrunk paths; otherwise use `chroma_db` and `data/processed/products.json`. Do this before `from recommend import get_recommendations`.
- **Serve frontend as static files:**  
  - Remove the current `@app.get("/")` that returns JSON.  
  - After defining all API routes (e.g. `/health`, `/recommend`), mount the frontend directory with `StaticFiles`:  
  `app.mount("/", StaticFiles(directory=str(REPO_ROOT / "frontend"), html=True), name="frontend")`.  
  - Use `REPO_ROOT = Path(__file__).resolve().parent.parent` so the directory is `.../frontend` (and in Docker, `COPY . .` gives `/app/frontend`).  
  - Register the mount **after** API routes so `/recommend` and `/health` are still handled by FastAPI.
- **CORS:** Keep existing CORS config. Same-origin frontend does not require `allow_origins=["*"]`; leave as-is or set to the Space URL if you later need a different frontend origin.

Result: GET `/` and GET `/index.html` serve the frontend; GET `/app.js`, `/style.css` work; POST `/recommend` and GET `/health` unchanged.

## 2. Dockerfile for API + frontend on the Space

**New file: `Dockerfile.api**` (or replace/rename existing Dockerfile on the Space)

- Base: `python:3.11-slim` (or match current Space Python).
- `WORKDIR /app`.
- Install system deps if needed (e.g. `build-essential` for some wheels), then `pip install -r requirements.txt`.
- `COPY . .` so `/app` contains `backend/`, `frontend/`, `requirements.txt`, and at runtime `shrunk_chroma_db/`, `data/processed/` if present (e.g. uploaded via HF).
- Expose port **7860** (HF Spaces Docker default).
- `CMD`: run FastAPI with uvicorn:  
`uvicorn backend.main:app --host 0.0.0.0 --port 7860`  
(or read port from `PORT` if HF sets it).

No need to run Streamlit or a second process.

## 3. HF Space configuration

- In the Space repo, the **Dockerfile** at the root should be this API Dockerfile (copy `Dockerfile.api` to `Dockerfile` or replace contents).
- **README.md** (or Space YAML): `sdk: docker`, `app_port: 7860` so HF routes traffic to 7860.
- **Secrets:** `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) as now.
- **Assets:** Same as current Space: `shrunk_chroma_db/` and `data/processed/products_shrunk.json` (or full chroma_db + products.json) so the backend can load the vector store and data.

## 4. Frontend API_URL behavior

- No change required. When the frontend is served from the same origin (e.g. `https://janusanb-gift-idea-gen.hf.space`), [frontend/app.js](frontend/app.js) already uses `API_URL = ''`, so `fetch(\`${API_URL}/recommend, ...)`becomes`fetch('/recommend', ...)`.

## 5. Optional: keep Streamlit as a second Space

- If you want to keep the current Streamlit UI as well, use a **second** Space (e.g. “gift-idea-gen-ui”) with the existing Streamlit Dockerfile and `app.py`. The “API + frontend” Space then becomes the main deployment for the HTML/JS frontend and `/recommend`.

## Summary of code/asset changes


| Item                               | Action                                                                                                                                                                                                                           |
| ---------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [backend/main.py](backend/main.py) | Set `CHROMA_DB_PATH` / `PROCESSED_DATA_PATH` from repo root (prefer shrunk) before importing `recommend`; remove GET `/` JSON handler; mount `StaticFiles(directory=REPO_ROOT/"frontend", html=True)` at `"/"` after API routes. |
| New `Dockerfile.api`               | Python 3.11-slim, install deps from requirements.txt, COPY app, CMD uvicorn backend.main:app --host 0.0.0.0 --port 7860.                                                                                                         |
| Space                              | Use this Dockerfile as the Space’s Dockerfile; app_port 7860; secrets and chroma/data assets as today.                                                                                                                           |


After deployment, the Space URL will serve the frontend at `/` and the backend at `/recommend` and `/health`.