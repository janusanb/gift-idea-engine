#!/usr/bin/env python3
"""
One-off script to build a smaller Chroma DB for deployment (e.g. Hugging Face Space).
Reads data/processed/products.json, subsets by strategy, writes products_shrunk.json
and builds shrunk_chroma_db/. Aim for ~1GB: tune --max-products and check with
  du -sh shrunk_chroma_db
"""
import argparse
import json
import math
import os
import random
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PROCESSED_PATH = REPO_ROOT / "data" / "processed" / "products.json"
SHRUNK_JSON_PATH = REPO_ROOT / "data" / "processed" / "products_shrunk.json"
SHRUNK_CHROMA_PATH = REPO_ROOT / "shrunk_chroma_db"


def load_products() -> list:
    if not PROCESSED_PATH.exists():
        print(f"Error: {PROCESSED_PATH} not found. Run backend/data_processor.py first.", file=sys.stderr)
        sys.exit(1)
    with open(PROCESSED_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def subset_random(products: list, max_products: int, seed: int | None) -> list:
    if seed is not None:
        random.seed(seed)
    n = min(max_products, len(products))
    return random.sample(products, n)


def _score(product: dict) -> float:
    rating = float(product.get("average_rating") or 0)
    reviews = int(product.get("reviews_count") or 0)
    return rating * math.log1p(reviews + 1)


def subset_best(products: list, max_products: int) -> list:
    sorted_products = sorted(products, key=_score, reverse=True)
    return sorted_products[:max_products]


def subset_category_balanced(products: list, max_products: int) -> list:
    from collections import defaultdict
    by_cat = defaultdict(list)
    for p in products:
        cat = str(p.get("category") or "Uncategorized").strip() or "Uncategorized"
        by_cat[cat].append(p)
    # Top N per category by score, then flatten and cap total
    per_cat = max(1, max_products // max(len(by_cat), 1))
    out = []
    for cat, items in by_cat.items():
        sorted_items = sorted(items, key=_score, reverse=True)
        out.extend(sorted_items[:per_cat])
    out = sorted(out, key=_score, reverse=True)
    return out[:max_products]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build a smaller product subset and Chroma DB in shrunk_chroma_db/."
    )
    parser.add_argument(
        "--strategy",
        choices=["random", "best", "category_balanced"],
        default="best",
        help="Subset strategy: best (by rating × log(reviews)), random, or category_balanced",
    )
    parser.add_argument(
        "--max-products",
        type=int,
        default=120_000,
        help="Max number of products to keep (default 120000; tune to get ~1GB DB)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Random seed for strategy=random (reproducible)",
    )
    args = parser.parse_args()

    products = load_products()
    print(f"Loaded {len(products)} products from {PROCESSED_PATH}")

    if args.strategy == "random":
        subset = subset_random(products, args.max_products, args.seed)
    elif args.strategy == "best":
        subset = subset_best(products, args.max_products)
    else:
        subset = subset_category_balanced(products, args.max_products)

    print(f"Subset: {len(subset)} products (strategy={args.strategy})")

    SHRUNK_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(SHRUNK_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(subset, f, indent=2, ensure_ascii=False)
    print(f"Wrote {SHRUNK_JSON_PATH}")

    # So embeddings module uses shrunk paths
    os.environ["CHROMA_DB_PATH"] = str(SHRUNK_CHROMA_PATH)
    os.environ["PROCESSED_DATA_PATH"] = str(SHRUNK_JSON_PATH)

    # Ensure backend is importable
    backend_dir = REPO_ROOT / "backend"
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    SHRUNK_CHROMA_PATH.mkdir(parents=True, exist_ok=True)

    from embeddings import build_vector_store

    print("Building vector store in shrunk_chroma_db/ ...")
    build_vector_store(force_rebuild=True)
    print("Done.")
    print(f"Check size: du -sh {SHRUNK_CHROMA_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
