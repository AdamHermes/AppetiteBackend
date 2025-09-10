from app.db.firestore import db

def search_recipes_by_ingredients(ingredients: list[str], top_k: int = 8):
    """
    Find recipes that contain any of the provided ingredients.
    Matches against `ingredient_names` (preprocessed lowercase).
    """
    results = []

    recipes_ref = db.collection("recipes")
    recipes = recipes_ref.stream()

    query_ingredients = [ing.strip().lower() for ing in ingredients]

    for doc in recipes:
        data = doc.to_dict()
        recipe_ingredients = data.get("ingredient_names", [])

        # simple matching: check overlap
        overlap = list(set(recipe_ingredients) & set(query_ingredients))
        if overlap:
            results.append({
                "id": doc.id,
                "title": data.get("title", "Unknown"),
                "matched_ingredients": overlap,
                "all_ingredients": recipe_ingredients
            })

    # Sort by how many ingredients matched, then cut to top_k
    results = sorted(results, key=lambda r: len(r["matched_ingredients"]), reverse=True)
    return results[:top_k]
