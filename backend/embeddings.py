import os
import json
from pathlib import Path
from typing import List, Dict, Any
import chromadb
from chromadb.utils import embedding_functions
from sentence_transformers import SentenceTransformer

_REPO_ROOT = Path(__file__).parent.parent


def _resolve_path(env_key: str, default: Path) -> Path:
    value = os.environ.get(env_key)
    if not value:
        return default
    p = Path(value)
    if not p.is_absolute():
        p = _REPO_ROOT / p
    return p


CHROMA_DB_PATH = _resolve_path("CHROMA_DB_PATH", _REPO_ROOT / "chroma_db")
PROCESSED_DATA_PATH = _resolve_path("PROCESSED_DATA_PATH", _REPO_ROOT / "data" / "processed" / "products.json")


def get_chroma_client():
    return chromadb.PersistentClient(path=str(CHROMA_DB_PATH))

class HuggingFaceEmbeddingFunction(embedding_functions.EmbeddingFunction):
    """Local embedding function using Hugging Face sentence-transformers."""
    
    def __init__(self, model_name: str = "paraphrase-MiniLM-L3-v2"):
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)
        self.device = self._get_device()
        if self.device != 'cpu':
            self.model = self.model.to(self.device)
    
    def _get_device(self):
        try:
            import torch
            if hasattr(torch.backends, 'mps') and torch.backends.mps.is_available():
                return 'mps'
            elif torch.cuda.is_available():
                return 'cuda'
        except ImportError:
            pass
        return 'cpu'
    
    def __call__(self, input: List[str]) -> List[List[float]]:
        embeddings = self.model.encode(
            input, 
            convert_to_numpy=True, 
            show_progress_bar=len(input) > 100,
            batch_size=256,
            device=self.device
        )
        return embeddings.tolist()

def get_embedding_function():
    return HuggingFaceEmbeddingFunction(model_name="all-MiniLM-L6-v2")

def create_embedding_text(product: Dict[str, Any]) -> str:
    title = product.get('title', '')
    category = product.get('category', 'Uncategorized')
    description = product.get('description', '')
    price = product.get('price', 0)
    currency = product.get('currency', 'USD')
    rating = product.get('average_rating', 0)
    reviews_count = product.get('reviews_count', 0)
    
    if isinstance(price, (int, float)):
        price_str = f"${price:.2f}" if price > 0 else "Price not specified"
    else:
        price_str = str(price)
    
    embedding_text = f"""
    {title}
    Category: {category}
    Description: {description}
    Price: {price_str} {currency}
    Rating: {rating} ({reviews_count} reviews)
    """
    
    return embedding_text.strip()

def load_products() -> List[Dict[str, Any]]:
    if not PROCESSED_DATA_PATH.exists():
        raise FileNotFoundError(
            f"Processed data not found at {PROCESSED_DATA_PATH}. "
            "Please run data_processor.py first."
        )
    
    with open(PROCESSED_DATA_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def build_vector_store(force_rebuild: bool = False):
    products = load_products()
    
    client = get_chroma_client()
    embedding_function = get_embedding_function()
    
    collection = client.get_or_create_collection(
        name="products",
        embedding_function=embedding_function
    )
    
    existing_count = collection.count()
    if existing_count > 0:
        if force_rebuild:
            client.delete_collection("products")
            collection = client.get_or_create_collection(
                name="products",
                embedding_function=embedding_function
            )
        else:
            response = input(f"Collection has {existing_count} products. Rebuild? (y/n): ")
            if response.lower() == 'y':
                client.delete_collection("products")
                collection = client.get_or_create_collection(
                    name="products",
                    embedding_function=embedding_function
                )
            else:
                return collection
    
    ids = []
    documents = []
    metadatas = []
    
    for idx, product in enumerate(products):
        product_id = str(product.get('asin', product.get('url', f"product_{idx}")))
        embedding_text = create_embedding_text(product)
        
        metadata = {
            "title": str(product.get('title', ''))[:500],
            "category": str(product.get('category', ''))[:200],
            "price": float(product.get('price', 0)),
            "currency": str(product.get('currency', 'USD')),
            "url": str(product.get('url', ''))[:500],
            "image_url": str(product.get('image_url', ''))[:500] if product.get('image_url') else '',
            "rating": float(product.get('average_rating', 0)),
            "reviews_count": int(product.get('reviews_count', 0)),
        }
        
        ids.append(product_id)
        documents.append(embedding_text)
        metadatas.append(metadata)
    
    batch_size = 100
    for i in range(0, len(ids), batch_size):
        collection.add(
            ids=ids[i:i+batch_size],
            documents=documents[i:i+batch_size],
            metadatas=metadatas[i:i+batch_size]
        )
    
    return collection

def get_collection():
    client = get_chroma_client()
    embedding_function = get_embedding_function()
    return client.get_or_create_collection(
        name="products",
        embedding_function=embedding_function
    )

def query_products(
    query_text: str,
    n_results: int = 10,
    where: Dict[str, Any] = None
) -> List[Dict[str, Any]]:
    collection = get_collection()
    results = collection.query(
        query_texts=[query_text],
        n_results=n_results,
        where=where
    )
    
    products = []
    if results['ids'] and len(results['ids'][0]) > 0:
        for i in range(len(results['ids'][0])):
            products.append({
                'id': results['ids'][0][i],
                'distance': results['distances'][0][i] if results.get('distances') else None,
                **results['metadatas'][0][i]
            })
    
    return products

if __name__ == "__main__":
    build_vector_store()
