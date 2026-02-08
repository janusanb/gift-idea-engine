---
title: Gift Idea Engine
sdk: streamlit
sdk_version: "1.28.0"
app_file: app.py
---

# Gift Idea Engine

A RAG-based gift recommendation system that uses thoughtful questions to generate personalized gift suggestions with AI-powered reasoning.

## Features

- Multi-step question flow to understand gift recipient preferences
- RAG (Retrieval-Augmented Generation) for semantic product search using free Hugging Face embeddings
- AI-generated recommendations with detailed reasoning
- Direct purchase links to products
- Fast response times (< 10 seconds)
- **No API costs for embeddings** - uses free local models

## Architecture

```
User Input (Question Flow)
        ↓
Intent Extraction (LLM parses answers into structured preferences)
        ↓
Embedding + Retrieval (Query product corpus via Chroma)
        ↓
Recommendation Generation (LLM ranks, filters, explains)
        ↓
Display Results (Product cards with reasoning + purchase links)
```

## Setup

### Prerequisites

- Python 3.8+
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
   # Edit .env and add your GOOGLE_API_KEY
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
│   ├── main.py              # FastAPI app
│   ├── data_processor.py    # Data cleaning and processing
│   ├── embeddings.py         # Chroma setup + embedding logic
│   ├── prompts.py           # LLM prompt templates
│   └── recommend.py         # Recommendation pipeline
├── frontend/
│   ├── index.html           # Main page
│   ├── style.css            # Styling
│   └── app.js               # Form logic + API calls
├── data/
│   ├── raw/                 # Original Kaggle dataset
│   └── processed/           # Cleaned data ready for embedding
├── chroma_db/               # Persisted vector store
├── requirements.txt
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

**Response:**
```json
{
  "recommendations": [
    {
      "product_id": "...",
      "title": "...",
      "price": "...",
      "image_url": "...",
      "purchase_url": "...",
      "reasoning": "...",
      "match_score": 0.85
    }
  ]
}
```

## Environment Variables

### Required
- `GOOGLE_API_KEY` or `GEMINI_API_KEY`: Your Google Gemini API key
  - **Only needed for:** Intent extraction and recommendation generation (LLM calls)
  - **Not needed for:** Embeddings (uses free Hugging Face models)
  - **Get your key at:** https://makersuite.google.com/app/apikey
  - **Note:** The code accepts both `GOOGLE_API_KEY` and `GEMINI_API_KEY` for compatibility

- `CORS_ALLOWED_ORIGINS`: Comma-separated list of allowed frontend origins
  - **Example:** `https://yourdomain.com,https://www.yourdomain.com`
  - **Development:** `http://localhost:8080,http://localhost:3000`
  - **Important:** In production, this must be set to your actual frontend domain(s)

### Optional
- `ENVIRONMENT`: Set to `development` for dev mode, `production` for production (default: `production`)
- `API_HOST`: Host for the API server (default: 0.0.0.0)
- `API_PORT`: Port for the API server (default: 8000)
  - **Note:** Railway and Render set `PORT` automatically - use that instead of `API_PORT`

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

## Shrunk DB for deployment

For Hugging Face Spaces (or any deployment where the full Chroma DB is too large), build a smaller subset:

```bash
python scripts/shrink_products.py --strategy best --max-products 120000
```

This writes `data/processed/products_shrunk.json` and builds `shrunk_chroma_db/`. The app automatically uses `shrunk_chroma_db/` when it exists. Tune `--max-products` so the directory is ~1GB: run `du -sh shrunk_chroma_db` and adjust if needed. Strategies: `best` (by rating and reviews), `random` (use `--seed` for reproducibility), `category_balanced`.

## Deploying to Hugging Face Spaces

The backend and ML pipeline (RAG + recommendations) can run as a **Streamlit app** on [Hugging Face Spaces](https://huggingface.co/spaces). The app uses the same logic as the FastAPI server.

- **Streamlit app:** `app.py` (run with `streamlit run app.py`).
- **Full steps:** See [DEPLOYMENT_HF_SPACES.md](DEPLOYMENT_HF_SPACES.md) for:
  - Creating a Space (Streamlit or Docker SDK)
  - Setting `GEMINI_API_KEY` as a secret
  - Adding `shrunk_chroma_db/` and `data/processed/products_shrunk.json` (recommended) or the full `chroma_db/` and `products.json` to the Space

## License

MIT
