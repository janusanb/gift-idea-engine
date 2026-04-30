import sys
import logging
from pathlib import Path

backend_dir = Path(__file__).parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, Dict, Any
import os
from dotenv import load_dotenv

from recommend import get_recommendations

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()

app = FastAPI(
    title="Gift Idea Engine API",
    description="RAG-based gift recommendation system",
    version="1.0.0"
)

allowed_origins_env = os.getenv("CORS_ALLOWED_ORIGINS", "")
if allowed_origins_env:
    allowed_origins = [origin.strip() for origin in allowed_origins_env.split(",") if origin.strip()]
else:
    # Local dev: frontend opened as file:// sends Origin: null; static servers use localhost ports
    allowed_origins = [
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "null",
    ]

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
    # recommendations may include judge_score, judge_rationale, and judge_breakdown fields
    recommendations: list
    intent: Optional[Dict[str, Any]] = None
    judge_meta: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

@app.get("/")
async def root():
    return {
        "message": "Gift Idea Engine API",
        "status": "running",
        "version": "1.0.0"
    }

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

if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", 8000))
    
    uvicorn.run(app, host=host, port=port)
