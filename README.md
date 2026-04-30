# Gift Idea Engine

A RAG-based gift recommendation system that uses thoughtful questions to generate personalized gift suggestions with AI-powered reasoning.

## Features

- Multi-step question flow to understand gift recipient preferences
- RAG (Retrieval-Augmented Generation) for semantic product search using free Hugging Face embeddings
- AI-generated recommendations with detailed reasoning
- Direct purchase links to products
- End-to-end latency depends on hardware, catalog size, retrieval settings, and optional Ollama judging
- **No API costs for embeddings** - uses free local models

## Architecture

```
User Input (Question Flow)
        ↓
Intent Extraction (Gemini → structured preferences + search queries)
        ↓
Embedding + Retrieval (Chroma + local sentence-transformers)
        ↓
Recommendation Generation (Gemini → top picks + reasoning + match_score)
        ↓
Optional LLM-as-Judge (Ollama → judge_score, rerank, rationale)
        ↓
Display Results (Product cards with dual scores + purchase links)
```

## Setup

### Prerequisites

- Python 3.10+ (3.12 recommended; matches CI/local testing)
- Google Gemini API key (only needed for LLM calls - intent extraction and recommendation generation)
  - **Note:** Embeddings use free Hugging Face models, so no API key needed for that part
  - Get your API key at: https://makersuite.google.com/app/apikey

### Installation

1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   
   **For Apple Silicon (M1/M2/M3) Macs - GPU Acceleration:**
   The code automatically detects and uses Apple's Metal Performance Shaders (MPS) for faster embeddings.
   Make sure you have PyTorch with MPS support (usually installed automatically with sentence-transformers).
   If you need to install PyTorch separately:
   ```bash
   pip install torch torchvision torchaudio
   ```
   The embedding function will automatically use MPS if available, significantly speeding up processing of large datasets.

3. Set up environment variables:
   ```bash
   cp .env.example .env
   # Edit .env and add GEMINI_API_KEY or GOOGLE_API_KEY
   # Note: Google API key is only needed for LLM calls (recommendations).
   # Embeddings use free Hugging Face models and don't require an API key.
   # Get your Google API key at: https://makersuite.google.com/app/apikey
   ```

4. Download the Amazon Products dataset from [Kaggle](https://www.kaggle.com/datasets/asaniczka/amazon-canada-products-2023-2-1m-products) and place the CSV/JSON file in `data/raw/`

5. Process the data:
   ```bash
   python backend/data_processor.py
   ```
   This will clean the data and save it to `data/processed/products.json`

6. Build the vector store:
   ```bash
   cd backend
   python embeddings.py
   cd ..
   ```
   This will create embeddings using free Hugging Face models and load them into Chroma. 
   The vector store will be persisted in `chroma_db/`
   - **First run will download the model** (~80MB for all-MiniLM-L6-v2)
   - No API key needed - embeddings are generated locally

7. Start the backend server (from project root):
   ```bash
   python run_server.py
   ```
   Or using uvicorn directly:
   ```bash
   uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
   ```
   The API will be available at `http://localhost:8000`
   - API documentation: `http://localhost:8000/docs`
   - Health check: `http://localhost:8000/health`

8. Open the frontend:
   - Option 1: Open `frontend/index.html` directly in your browser
   - Option 2: Serve it with a local server:
     ```bash
     # Using Python
     cd frontend
     python -m http.server 8080
     ```
     Then open `http://localhost:8080` in your browser

## Project Structure

```
gift-idea-engine/
├── backend/
│   ├── main.py              # FastAPI app + CORS
│   ├── data_processor.py    # Data cleaning and processing
│   ├── embeddings.py        # Chroma + embedding logic
│   ├── prompts.py           # LLM / judge prompt templates
│   ├── recommend.py         # Pipeline (intent → retrieve → generate → judge)
│   └── judge.py             # Optional Ollama LLM-as-judge
├── frontend/
│   ├── index.html           # Main page
│   ├── style.css            # Styling
│   └── app.js               # Form logic + API calls
├── data/
│   ├── raw/                 # Original dataset (gitignored; add locally)
│   └── processed/           # Cleaned JSON (gitignored; produced by pipeline)
├── chroma_db/               # Vector store (gitignored; built locally)
├── run_server.py            # Dev entrypoint (uvicorn)
├── requirements.txt
├── LICENSE                  # MIT
└── README.md
```

## API Endpoints

### POST `/recommend`

Generate gift recommendations based on user preferences.

**Request Body:**
```json
{
  "recipient": "Partner",
  "occasion": "Birthday",
  "budget": "$50-100",
  "hobbies": "Reading, hiking, cooking",
  "pain_points": "Always loses keys",
  "vibe": "Practical"
}
```

**Response (success):**
```json
{
  "recommendations": [
    {
      "product_id": "...",
      "title": "...",
      "price": "...",
      "currency": "USD",
      "image_url": "...",
      "purchase_url": "...",
      "reasoning": "...",
      "match_score": 0.85,
      "judge_score": 0.82,
      "judge_rationale": "...",
      "judge_breakdown": { "fit": 4, "interest": 5, "pain": 3, "vibe": 4, "budget": 4 }
    }
  ],
  "intent": { "recipient_type": "...", "search_queries": ["..."], "budget_min": 0, "budget_max": 0 },
  "judge_meta": { "judge_provider": "ollama", "judge_model": "qwen2.5:7b", "judged_count": 5 },
  "error": null
}
```

If Ollama is unavailable, recommendations may omit `judge_*` fields and `judge_meta` may contain `"error": "..."`.

## Environment Variables

Copy `.env.example` to `.env` and fill in values. **Never commit `.env`** (it is gitignored).

### Required (Gemini)
- `GOOGLE_API_KEY` or `GEMINI_API_KEY`: Google Gemini API key for intent + recommendation steps
  - **Get your key:** https://makersuite.google.com/app/apikey
  - Embeddings run locally and do not use this key

### Required for any public or shared deployment (CORS)
- `CORS_ALLOWED_ORIGINS`: Comma-separated list of allowed browser origins (your real frontend URLs)
  - **Production example:** `https://yourdomain.com,https://www.yourdomain.com`
  - If unset, the API uses a **local development** default list (localhost ports + `null` for `file://` pages). **Set this explicitly before exposing the API on the internet.**

### Optional
- `API_HOST`: Host for the API server (default: `0.0.0.0`)
- `API_PORT`: Port for the API server (default: `8000`); some hosts use `PORT` instead
- `OLLAMA_BASE_URL`: Ollama server (default: `http://localhost:11434`)
- `OLLAMA_JUDGE_MODEL`: Judge model tag (default: `qwen2.5:7b`)
- `RETRIEVAL_MAX_QUERIES` / `RETRIEVAL_N_PER_QUERY`: Cap retrieval work for faster local runs (see `.env.example`)

## Local LLM-as-Judge with Ollama

The app can run a second-pass judge with a local Ollama model after Gemini generates recommendations.
This keeps the judge independent from the generator (different model/runtime), reproducible for open-source users, and avoids additional paid API calls for judging.

```bash
# 1. Install Ollama
# https://ollama.com/download

# 2. Pull the judge model
ollama pull qwen2.5:7b

# 3. Ensure the Ollama daemon is running
ollama serve

# 4. Configure .env
cp .env.example .env
# then set GEMINI_API_KEY and optionally:
# OLLAMA_BASE_URL=http://localhost:11434
# OLLAMA_JUDGE_MODEL=qwen2.5:7b

# 5. Start the API
python run_server.py
```

## Models Used

### Embeddings
The system uses **Hugging Face's `all-MiniLM-L6-v2`** model for embeddings:
- ✅ **Free** - No API costs
- ✅ **Local** - Runs on your machine
- ✅ **Fast** - Lightweight and efficient
- ✅ **Good quality** - Excellent for semantic search

You can change the model in `backend/embeddings.py` by modifying the `model_name` parameter in `get_embedding_function()`.

### LLM (Language Model)
The system uses **Google Gemini 2.5 Flash** for intent extraction and recommendation generation:
- Uses `gemini-2.5-flash` model by default (fast and cost-effective)
- Can be changed to other models like `gemini-1.5-pro` or `gemini-2.5-pro` for better quality
- Edit `backend/recommend.py` to change the model: `genai.GenerativeModel('model-name')`

### LLM Judge (Local)
When configured, the system uses **Ollama `qwen2.5:7b`** to judge and rerank generated recommendations:
- Runs locally through Ollama (`OLLAMA_BASE_URL`)
- Adds `judge_score`, `judge_rationale`, and `judge_breakdown` fields to recommendation items
- If Ollama is unavailable, the API returns unjudged recommendations with a `judge_meta.error`

## Dataset and third-party content

Product data comes from third-party sources (e.g. Kaggle Amazon-style listings). You are responsible for complying with the dataset license and Amazon / merchant terms if you redistribute or deploy derived data. This repository does **not** ship the full product corpus; you build `data/processed/` and `chroma_db/` locally.

## Security

- Do not commit API keys or `.env` files.
- Use `CORS_ALLOWED_ORIGINS` in any environment reachable beyond your machine.
- The judge calls a user-controlled Ollama URL (`OLLAMA_BASE_URL`); only point it at servers you trust.

## Contributing

Issues and pull requests are welcome. For larger changes, open an issue first so we can align on scope.

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
