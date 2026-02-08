import sys
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Set Chroma paths before importing recommend (same as app.py for HF Spaces)
REPO_ROOT = Path(__file__).resolve().parent.parent
SHRUNK_CHROMA = REPO_ROOT / "shrunk_chroma_db"
SHRUNK_PRODUCTS = REPO_ROOT / "data" / "processed" / "products_shrunk.json"
if SHRUNK_CHROMA.exists():
    os.environ["CHROMA_DB_PATH"] = str(SHRUNK_CHROMA)
    os.environ["PROCESSED_DATA_PATH"] = str(SHRUNK_PRODUCTS)
else:
    os.environ["CHROMA_DB_PATH"] = str(REPO_ROOT / "chroma_db")
    os.environ["PROCESSED_DATA_PATH"] = str(REPO_ROOT / "data" / "processed" / "products.json")

backend_dir = Path(__file__).parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Dict, Any

from recommend import get_recommendations

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Gift Idea Engine API",
    description="RAG-based gift recommendation system",
    version="1.0.0"
)

allowed_origins_env = os.getenv("CORS_ALLOWED_ORIGINS", "")
if allowed_origins_env:
    allowed_origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]
else:
    allowed_origins = []

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True if "*" not in allowed_origins else False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    expose_headers=["*"],
    max_age=3600,
)

class RecommendationRequest(BaseModel):
    recipient: str
    occasion: str
    budget: str
    hobbies: str
    pain_points: str
    vibe: str

class RecommendationResponse(BaseModel):
    recommendations: list
    intent: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

@app.get("/health")
async def health():
    return {"status": "healthy"}

@app.post("/recommend", response_model=RecommendationResponse)
async def recommend(request: RecommendationRequest):
    try:
        user_responses = {
            "recipient": request.recipient,
            "occasion": request.occasion,
            "budget": request.budget,
            "hobbies": request.hobbies,
            "pain_points": request.pain_points,
            "vibe": request.vibe
        }
        
        result = get_recommendations(user_responses)
        return RecommendationResponse(**result)
    
    except Exception as e:
        logger.error(f"Error generating recommendations: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="An error occurred while generating recommendations. Please try again later."
        )

# Serve frontend static files; mount after API routes so /recommend and /health take precedence
app.mount("/", StaticFiles(directory=str(REPO_ROOT / "frontend"), html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    
    uvicorn.run(app, host=host, port=port)
