from fastapi import APIRouter, UploadFile, File, Query, HTTPException
from app.services.searchIngredients import search_recipes_by_ingredients
from app.services.gemini_api import extract_ingredients_from_image

router = APIRouter(prefix="/api/v1/ingredients", tags=["ingredients"])

@router.post("/search")
async def search_by_upload(
    file: UploadFile = File(...),
    top_k: int = Query(8, ge=1, le=20)
):
    try:
        # 1. Read image
        image_bytes = await file.read()

        # 2. Gemini → ingredient names
        ingredients = extract_ingredients_from_image(image_bytes)
        if not ingredients:
            raise HTTPException(status_code=400, detail="No ingredients detected in image")

        # 3. Firestore search
        recipes = search_recipes_by_ingredients(ingredients, top_k=top_k)

        return {
            "detected_ingredients": ingredients,
            "results": recipes
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error during search: {str(e)}")
