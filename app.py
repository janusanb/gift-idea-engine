"""
Gift Idea Engine — Streamlit app for Hugging Face Spaces.
Uses the same backend (recommend + embeddings) as the FastAPI server.
"""
import os
import sys
from pathlib import Path

# Ensure backend is importable when running from repo root (e.g. HF Spaces)
REPO_ROOT = Path(__file__).resolve().parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

# Hugging Face Spaces injects secrets as env vars; dotenv is optional
try:
    from dotenv import load_dotenv
    load_dotenv(REPO_ROOT / ".env")
except Exception:
    pass

# ---------------------------------------------------------------------------
# Prefer shrunk DB when present (for Space deployment); set env before importing backend
# ---------------------------------------------------------------------------
SHRUNK_CHROMA = REPO_ROOT / "shrunk_chroma_db"
SHRUNK_PRODUCTS = REPO_ROOT / "data" / "processed" / "products_shrunk.json"
if SHRUNK_CHROMA.exists():
    CHROMA_DB_PATH = SHRUNK_CHROMA
    PROCESSED_DATA_PATH = SHRUNK_PRODUCTS
else:
    CHROMA_DB_PATH = REPO_ROOT / "chroma_db"
    PROCESSED_DATA_PATH = REPO_ROOT / "data" / "processed" / "products.json"

os.environ["CHROMA_DB_PATH"] = str(CHROMA_DB_PATH)
os.environ["PROCESSED_DATA_PATH"] = str(PROCESSED_DATA_PATH)

# ---------------------------------------------------------------------------
# Pre-flight: check for Chroma DB and API key before importing recommend
# ---------------------------------------------------------------------------
API_KEY = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")


def check_setup():
    """Return (ok: bool, message: str)."""
    if not API_KEY:
        return False, (
            "**Missing API key.** Set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in your "
            "Space's **Settings → Repository secrets**. "
            "[Get a key](https://makersuite.google.com/app/apikey)."
        )
    if not CHROMA_DB_PATH.exists():
        return False, (
            "**Chroma DB not found.** For this Space to work, the vector store must be present. "
            "Use `chroma_db/` or `shrunk_chroma_db/` (from `scripts/shrink_products.py`). "
            "Add the chosen folder to this repository."
        )
    if not PROCESSED_DATA_PATH.exists():
        return False, (
            "**Processed product data not found.** Add `data/processed/products.json` or "
            "`data/processed/products_shrunk.json` to this repo."
        )
    return True, ""


setup_ok, setup_message = check_setup()

if not setup_ok:
    st.set_page_config(page_title="Gift Idea Engine", page_icon="🎁", layout="centered")
    st.title("🎁 Gift Idea Engine")
    st.error(setup_message)
    st.stop()

# Import backend after env/paths are validated
from recommend import get_recommendations

# ---------------------------------------------------------------------------
# Streamlit UI
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Gift Idea Engine",
    page_icon="🎁",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.title("🎁 Gift Idea Engine")
st.caption("RAG-based gift recommendations with AI reasoning")

with st.form("preferences"):
    st.subheader("Tell us about the gift")
    col1, col2 = st.columns(2)
    with col1:
        recipient = st.text_input("Who is it for?", placeholder="e.g. Partner, Mom, Friend")
        occasion = st.text_input("Occasion", placeholder="e.g. Birthday, Anniversary")
        budget = st.text_input("Budget", placeholder="e.g. $50–100 or Under $30")
    with col2:
        hobbies = st.text_area("Hobbies / interests", placeholder="e.g. Reading, hiking, cooking")
        pain_points = st.text_area("Pain points or practical needs", placeholder="e.g. Always loses keys")
        vibe = st.text_input("Vibe", placeholder="e.g. Practical, Luxurious, Fun")
    submitted = st.form_submit_button("Get recommendations")

if submitted:
    if not recipient and not occasion and not budget and not hobbies and not pain_points and not vibe:
        st.warning("Please fill in at least one field.")
    else:
        user_responses = {
            "recipient": recipient or "",
            "occasion": occasion or "",
            "budget": budget or "",
            "hobbies": hobbies or "",
            "pain_points": pain_points or "",
            "vibe": vibe or "",
        }
        with st.spinner("Finding the best gifts…"):
            result = get_recommendations(user_responses)

        if result.get("error"):
            st.error(result["error"])
        else:
            recs = result.get("recommendations") or []
            if not recs:
                st.info("No recommendations found for this combination. Try adjusting budget or preferences.")
            else:
                st.success(f"Found {len(recs)} recommendation(s).")
                for i, r in enumerate(recs, 1):
                    with st.container():
                        title = r.get("title") or "Product"
                        price = r.get("price", "")
                        currency = r.get("currency", "USD")
                        reasoning = r.get("reasoning") or ""
                        purchase_url = r.get("purchase_url") or ""
                        image_url = r.get("image_url") or ""
                        match_score = r.get("match_score")
                        score_str = f"Match: {match_score:.0%}" if isinstance(match_score, (int, float)) else ""

                        col_img, col_text = st.columns([1, 3])
                        with col_img:
                            if image_url:
                                st.image(image_url, use_container_width=True)
                            else:
                                st.write("*(no image)*")
                        with col_text:
                            st.subheader(f"{i}. {title}")
                            st.caption(f"{price} {currency}  {score_str}")
                            st.write(reasoning)
                            if purchase_url:
                                st.link_button("View / Buy", purchase_url)
                        st.divider()
