import json
import logging
import os
from typing import Any, Dict, List, Tuple

from ollama import Client

from prompts import get_judge_prompt

logger = logging.getLogger(__name__)


def _strip_json_fences(text: str) -> str:
    response_text = text.strip()
    if response_text.startswith("```json"):
        response_text = response_text[7:]
    if response_text.startswith("```"):
        response_text = response_text[3:]
    if response_text.endswith("```"):
        response_text = response_text[:-3]
    return response_text.strip()


_SCORE_DIMS = ("fit", "interest", "pain", "vibe", "budget")


def _parse_dim(scores: Dict[str, Any], key: str) -> float | None:
    raw = scores.get(key)
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def _overall_from_rubric_scores(scores: Dict[str, Any]) -> float | None:
    """If all five rubric dimensions are present, map mean(1..5) -> 0..1."""
    values: list[float] = []
    for key in _SCORE_DIMS:
        x = _parse_dim(scores, key)
        if x is None:
            return None
        values.append(x)
    mean_score = sum(values) / len(values)
    if mean_score <= 1.0 + 1e-6:
        return max(0.0, min(1.0, mean_score))
    return max(0.0, min(1.0, mean_score / 5.0))


def _normalize_reported_overall(raw: Any) -> float:
    """
    Models often return overall on 1..5 instead of 0..1. Clamping >1 to 1 made every card 100%.
    """
    try:
        x = float(raw)
    except (TypeError, ValueError):
        return 0.0
    if x <= 1.0 + 1e-6:
        return max(0.0, min(1.0, x))
    if x <= 5.0 + 1e-6:
        return max(0.0, min(1.0, x / 5.0))
    if x <= 100.0 + 1e-6:
        return max(0.0, min(1.0, x / 100.0))
    return max(0.0, min(1.0, x / 5.0))


def _dim_int_for_breakdown(scores: Dict[str, Any], key: str) -> int:
    x = _parse_dim(scores, key)
    if x is None:
        return 0
    return int(round(max(1.0, min(5.0, x))))


def judge_recommendations(
    intent_json: Dict[str, Any], recommendations: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    if not recommendations:
        return recommendations, {
            "judge_provider": "ollama",
            "judge_model": os.getenv("OLLAMA_JUDGE_MODEL", "qwen2.5:7b"),
            "judged_count": 0,
        }

    model_name = os.getenv("OLLAMA_JUDGE_MODEL", "qwen2.5:7b")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    prompt = get_judge_prompt(intent_json, recommendations)

    client = Client(host=base_url)
    response = client.chat(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        format="json",
        options={"temperature": 0.1},
    )

    content = (response.get("message") or {}).get("content", "")
    if not content:
        raise ValueError("Judge returned an empty response")

    parsed = json.loads(_strip_json_fences(content))
    judgments = parsed.get("judgments")
    if not isinstance(judgments, list):
        raise ValueError("Judge response did not include a judgments list")

    judgments_by_id = {}
    for judgment in judgments:
        if not isinstance(judgment, dict):
            continue
        product_id = str(judgment.get("product_id", "")).strip()
        if not product_id:
            continue
        judgments_by_id[product_id] = judgment

    enriched_recommendations: List[Dict[str, Any]] = []
    for recommendation in recommendations:
        current = dict(recommendation)
        product_id = str(current.get("product_id", "")).strip()
        judgment = judgments_by_id.get(product_id, {})
        scores = judgment.get("scores") if isinstance(judgment.get("scores"), dict) else {}
        from_rubric = _overall_from_rubric_scores(scores)
        if from_rubric is not None:
            judge_score = from_rubric
        else:
            judge_score = _normalize_reported_overall(judgment.get("overall"))

        current["judge_score"] = judge_score
        current["judge_rationale"] = judgment.get("rationale", "")
        current["judge_breakdown"] = {
            "fit": _dim_int_for_breakdown(scores, "fit"),
            "interest": _dim_int_for_breakdown(scores, "interest"),
            "pain": _dim_int_for_breakdown(scores, "pain"),
            "vibe": _dim_int_for_breakdown(scores, "vibe"),
            "budget": _dim_int_for_breakdown(scores, "budget"),
        }
        enriched_recommendations.append(current)

    enriched_recommendations.sort(key=lambda rec: rec.get("judge_score", 0), reverse=True)

    judge_meta = {
        "judge_provider": "ollama",
        "judge_model": model_name,
        "judge_base_url": base_url,
        "judged_count": len(judgments_by_id),
    }
    return enriched_recommendations, judge_meta
