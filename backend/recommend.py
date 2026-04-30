import os
import json
import logging
import time
from typing import Dict, Any, List
import google.generativeai as genai
from dotenv import load_dotenv

from embeddings import query_products
from prompts import get_intent_extraction_prompt, get_recommendation_generation_prompt

logger = logging.getLogger(__name__)

try:
    from judge import judge_recommendations
except Exception:
    judge_recommendations = None

load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GOOGLE_API_KEY or GEMINI_API_KEY not found in environment variables")

genai.configure(api_key=api_key)
model = genai.GenerativeModel('gemini-2.5-flash')


def _get_int_env(name: str, default: int, minimum: int = 1) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    try:
        value = int(raw_value)
    except ValueError:
        logger.warning("Invalid integer for %s=%s. Using default=%d", name, raw_value, default)
        return default
    return max(minimum, value)

def extract_intent(user_responses: Dict[str, str]) -> Dict[str, Any]:
    prompt = get_intent_extraction_prompt(user_responses)
    
    try:
        full_prompt = f"""You are a helpful assistant that extracts structured data from user responses. Always return valid JSON.

{prompt}"""
        
        response = model.generate_content(
            full_prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.3,
                response_mime_type="application/json"
            )
        )
        
        response_text = response.text.strip()
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()
        
        return json.loads(response_text)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON response from Gemini: {str(e)}. Response: {response_text[:200]}", exc_info=True)
        raise ValueError("Failed to parse response from AI service")
    except Exception as e:
        logger.error(f"Gemini API error: {str(e)}", exc_info=True)
        raise Exception("AI service error occurred")

def retrieve_products(intent_json: Dict[str, Any], n_per_query: int = 10) -> List[Dict[str, Any]]:
    search_queries = intent_json.get('search_queries', [])
    max_queries = _get_int_env("RETRIEVAL_MAX_QUERIES", default=2)
    n_per_query = _get_int_env("RETRIEVAL_N_PER_QUERY", default=min(n_per_query, 5))
    search_queries = search_queries[:max_queries]
    budget_min = intent_json.get('budget_min', 0)
    budget_max = intent_json.get('budget_max', 0)
    logger.info(
        "retrieve_products limits applied max_queries=%d n_per_query=%d effective_queries=%d",
        max_queries,
        n_per_query,
        len(search_queries),
    )
    
    where_clause = None
    if budget_max > 0:
        budget_min_float = float(budget_min)
        budget_max_float = float(budget_max)
        
        if budget_min_float == budget_max_float:
            where_clause = {"price": budget_min_float}
        elif budget_min_float > 0:
            where_clause = {
                "$and": [
                    {"price": {"$gte": budget_min_float}},
                    {"price": {"$lte": budget_max_float}}
                ]
            }
        else:
            where_clause = {"price": {"$lte": budget_max_float}}
    
    all_products = []
    seen_ids = set()
    
    for query in search_queries:
        query_start = time.perf_counter()
        products = query_products(
            query_text=query,
            n_results=n_per_query,
            where=where_clause
        )
        logger.info("retrieve_products query completed query='%s' results=%d elapsed_ms=%.1f", query, len(products), (time.perf_counter() - query_start) * 1000)
        
        for product in products:
            product_id = product.get('id') or product.get('url', '')
            if product_id not in seen_ids:
                seen_ids.add(product_id)
                all_products.append(product)
    
    if not all_products and budget_max > 0:
        for query in search_queries:
            products = query_products(
                query_text=query,
                n_results=n_per_query,
                where=None
            )
            for product in products:
                product_id = product.get('id') or product.get('url', '')
                if product_id not in seen_ids:
                    seen_ids.add(product_id)
                    all_products.append(product)
    
    return all_products

def generate_recommendations(intent_json: Dict[str, Any], retrieved_products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not retrieved_products:
        return []
    
    prompt = get_recommendation_generation_prompt(intent_json, retrieved_products)
    
    try:
        full_prompt = f"""You are a thoughtful gift recommendation engine. Always return valid JSON.

{prompt}"""
        
        response = model.generate_content(
            full_prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.7,
                response_mime_type="application/json"
            )
        )
        
        response_text = response.text.strip()
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()
        
        result = json.loads(response_text)
        return result.get('recommendations', [])
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse JSON response from Gemini: {str(e)}. Response: {response_text[:200]}", exc_info=True)
        raise ValueError("Failed to parse response from AI service")
    except Exception as e:
        logger.error(f"Gemini API error: {str(e)}", exc_info=True)
        raise Exception("AI service error occurred")

def get_recommendations(user_responses: Dict[str, str]) -> Dict[str, Any]:
    request_start = time.perf_counter()
    try:
        stage_start = time.perf_counter()
        intent_json = extract_intent(user_responses)
        logger.info("recommendation stage complete stage=intent elapsed_ms=%.1f", (time.perf_counter() - stage_start) * 1000)

        stage_start = time.perf_counter()
        retrieved_products = retrieve_products(intent_json)
        logger.info("recommendation stage complete stage=retrieve elapsed_ms=%.1f products=%d", (time.perf_counter() - stage_start) * 1000, len(retrieved_products))
        
        if not retrieved_products:
            return {
                "recommendations": [],
                "error": "No products found matching your criteria. Try adjusting your budget or preferences."
            }
        
        stage_start = time.perf_counter()
        recommendations = generate_recommendations(intent_json, retrieved_products)
        logger.info("recommendation stage complete stage=generate elapsed_ms=%.1f recommendations=%d", (time.perf_counter() - stage_start) * 1000, len(recommendations))

        judge_meta = None
        if recommendations:
            try:
                stage_start = time.perf_counter()
                if judge_recommendations is None:
                    judge_meta = {"error": "Judge module unavailable. Install optional dependencies and retry."}
                else:
                    recommendations, judge_meta = judge_recommendations(intent_json, recommendations)
                logger.info("recommendation stage complete stage=judge elapsed_ms=%.1f", (time.perf_counter() - stage_start) * 1000)
            except Exception as judge_error:
                logger.warning(f"Ollama judge failed; returning unjudged recommendations: {str(judge_error)}", exc_info=True)
                judge_meta = {"error": f"Ollama judge unavailable: {str(judge_error)}"}
        
        logger.info("recommendation request complete elapsed_ms=%.1f", (time.perf_counter() - request_start) * 1000)
        return {
            "recommendations": recommendations,
            "intent": intent_json,
            "judge_meta": judge_meta
        }
    
    except ValueError as e:
        logger.error(f"Error parsing response: {str(e)}", exc_info=True)
        return {
            "recommendations": [],
            "error": "An error occurred while processing your request. Please try again."
        }
    except Exception as e:
        logger.error(f"Error generating recommendations: {str(e)}", exc_info=True)
        return {
            "recommendations": [],
            "error": "An error occurred while generating recommendations. Please try again."
        }
