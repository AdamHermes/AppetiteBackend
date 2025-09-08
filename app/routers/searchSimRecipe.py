import requests
import faiss
import numpy as np
from io import BytesIO
from PIL import Image
from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from app.services.searchSimRecipe import encode_image, get_all_recipe_embeddings, get_recipe_details

# ------------------------
# Setup
# ------------------------
router = APIRouter(prefix="/api/v1/similarity", tags=["similarity"])

# Global FAISS index and mapping (id -> details)
faiss_index = None
id_mapping = []

def build_faiss_index():
    global faiss_index, id_mapping

    recipes = get_all_recipe_embeddings()
    if not recipes:
        return

    # Stack embeddings into numpy array
    embeddings = np.vstack([r["embedding"] for r in recipes]).astype("float32")

    # Normalize (for cosine similarity)
    faiss.normalize_L2(embeddings)

    # Create index (inner product == cosine after normalization)
    dim = embeddings.shape[1]
    faiss_index = faiss.IndexFlatIP(dim)
    faiss_index.add(embeddings)

    # Store mapping
    id_mapping = [r["id"] for r in recipes]

# Build index once at startup
build_faiss_index()

# ------------------------
# API Endpoints
# ------------------------

@router.post("/by-upload")
async def search_by_upload(
    file: UploadFile = File(...),
    top_k: int = Query(8, ge=1, le=20)
):
    """Find top-k similar recipes given an uploaded image"""
    if faiss_index is None:
        raise HTTPException(status_code=404, detail="FAISS index not built")

    try:
        pil_img = Image.open(BytesIO(await file.read())).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image file")

    query_vec = encode_image(pil_img).reshape(1, -1).astype("float32")
    faiss.normalize_L2(query_vec)

    # Search
    sims, idxs = faiss_index.search(query_vec, top_k)

    results = []
    for score, idx in zip(sims[0], idxs[0]):
        recipe_id = id_mapping[idx]
        details = get_recipe_details(recipe_id)
        if details:
            results.append({**details, "similarity": float(score)})

    return {"results": results}


@router.get("/by-url")
def search_by_url(
    url: str = Query(..., description="Publicly accessible image URL"),
    top_k: int = Query(8, ge=1, le=20)
):
    """Find top-k similar recipes given an image URL"""
    if faiss_index is None:
        raise HTTPException(status_code=404, detail="FAISS index not built")

    try:
        response = requests.get(url, timeout=10)
        pil_img = Image.open(BytesIO(response.content)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image URL")

    query_vec = encode_image(pil_img).reshape(1, -1).astype("float32")
    faiss.normalize_L2(query_vec)

    # Search
    sims, idxs = faiss_index.search(query_vec, top_k)

    results = []
    for score, idx in zip(sims[0], idxs[0]):
        recipe_id = id_mapping[idx]
        details = get_recipe_details(recipe_id)
        if details:
            results.append({**details, "similarity": float(score)})

    return {"results": results}
