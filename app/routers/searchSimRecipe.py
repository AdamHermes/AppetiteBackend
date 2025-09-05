import requests
from io import BytesIO
from PIL import Image
from sklearn.metrics.pairwise import cosine_similarity
from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from app.services.searchSimRecipe import encode_image, get_all_recipe_embeddings, get_recipe_details
# ------------------------
# Setup
# ------------------------
router = APIRouter(prefix="/api/v1/similarity", tags=["similarity"])
# ------------------------
# API Endpoints
# ------------------------

@router.post("/by-upload")
async def search_by_upload(
    file: UploadFile = File(...),
    top_k: int = Query(5, ge=1, le=20)
):
    """Find top-k similar recipes given an uploaded image"""
    try:
        pil_img = Image.open(BytesIO(await file.read())).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image file")

    query_vec = encode_image(pil_img).reshape(1, -1)
    recipes = get_all_recipe_embeddings()
    if not recipes:
        raise HTTPException(status_code=404, detail="No recipe embeddings found")

    sims = []
    for r in recipes:
        sim = cosine_similarity(query_vec, r["embedding"].reshape(1, -1))[0][0]
        details = get_recipe_details(r["id"])
        if details:
            sims.append({**details, "similarity": float(sim)})

    sims.sort(key=lambda x: x["similarity"], reverse=True)
    return {"results": sims[:top_k]}


@router.get("/by-url")
def search_by_url(
    url: str = Query(..., description="Publicly accessible image URL"),
    top_k: int = Query(5, ge=1, le=20)
):
    """Find top-k similar recipes given an image URL"""
    try:
        response = requests.get(url, timeout=10)
        pil_img = Image.open(BytesIO(response.content)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid image URL")

    query_vec = encode_image(pil_img).reshape(1, -1)
    recipes = get_all_recipe_embeddings()
    if not recipes:
        raise HTTPException(status_code=404, detail="No recipe embeddings found")

    sims = []
    for r in recipes:
        sim = cosine_similarity(query_vec, r["embedding"].reshape(1, -1))[0][0]
        details = get_recipe_details(r["id"])
        if details:
            sims.append({**details, "similarity": float(sim)})

    sims.sort(key=lambda x: x["similarity"], reverse=True)
    return {"results": sims[:top_k]}
