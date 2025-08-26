#!/usr/bin/env python3
"""
Import TheMealDB meals.json into Firebase Firestore.

Input format (your previously fetched file):
{
  "source": "TheMealDB",
  "api_key_used": "...",
  "count_requested": 100,
  "count_collected": 100,
  "meals": [ { ... TheMealDB meal object ..., "contributor_id": "<UID>"? }, ... ]
}

Each meal will be normalized and written to /recipes/{id_prefix}{idMeal}.
- Default id_prefix: "tmdb_"  (avoid collisions with your Food.com integer IDs)
- If a meal has "contributor_id", it is written to "contributorId" (string UID).
- Rating fields are initialized to 0 so your app can aggregate later.

Usage:
  export GOOGLE_APPLICATION_CREDENTIALS=/path/to/serviceAccount.json
  python db_init/import_themealdb.py --in db_init/meals_with_contributors.json --limit 100 --merge
"""

import os
import json
import argparse
from typing import Any, Dict, List, Optional

from tqdm import tqdm

import firebase_admin
from firebase_admin import credentials, firestore


# ---------------------------
# Firebase init
# ---------------------------
def ensure_app():
    if not firebase_admin._apps:
        creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if creds_path and os.path.isfile(creds_path):
            firebase_admin.initialize_app(credentials.Certificate(creds_path))
        else:
            # Falls back to ADC if available (gcloud auth, etc.)
            firebase_admin.initialize_app()
    return firestore.client()


# ---------------------------
# Normalization helpers
# ---------------------------
def _clean(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    s2 = str(s).strip()
    return s2 if s2 else None

def split_tags(str_tags: Optional[str]) -> List[str]:
    """
    TheMealDB uses a comma-separated string in `strTags`, e.g. "Pasta,Meat,Curry".
    """
    if not str_tags:
        return []
    tags = [t.strip() for t in str(str_tags).split(",")]
    return [t for t in tags if t]

def extract_ingredients(meal: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    Build a compact [{ingredient, measure}] list from strIngredient1..20 / strMeasure1..20.
    """
    out: List[Dict[str, str]] = []
    for i in range(1, 21):
        ing = _clean(meal.get(f"strIngredient{i}"))
        mea = _clean(meal.get(f"strMeasure{i}"))
        if ing:
            out.append({"ingredient": ing, "measure": mea or ""})
    return out

def build_search_keywords(name: Optional[str], category: Optional[str], area: Optional[str], tags: List[str]) -> List[str]:
    parts = []
    if name: parts += str(name).lower().split()
    if category: parts += str(category).lower().split()
    if area: parts += str(area).lower().split()
    parts += [t.lower() for t in tags]
    # unique, keep order
    seen = set()
    result = []
    for p in parts:
        if p and p not in seen:
            seen.add(p)
            result.append(p)
    return result

def normalize_meal(meal: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert raw TheMealDB meal to your Firestore recipe document.
    """
    name = _clean(meal.get("strMeal"))
    category = _clean(meal.get("strCategory"))
    area = _clean(meal.get("strArea"))
    instructions = _clean(meal.get("strInstructions"))
    thumb = _clean(meal.get("strMealThumb"))
    youtube = _clean(meal.get("strYoutube"))
    source_url = _clean(meal.get("strSource"))
    str_tags = _clean(meal.get("strTags"))
    tags = split_tags(str_tags)
    ingredients = extract_ingredients(meal)
    contributor_uid = _clean(meal.get("contributor_id"))  # from your earlier enrichment step

    # Compose Firestore doc
    doc = {
        # core
        "name": name or "",
        "category": category,
        "area": area,
        "instructions": instructions,
        "thumbnail": thumb,
        "youtubeUrl": youtube,
        "sourceUrl": source_url,
        "tags": tags,
        "ingredients": ingredients,  # [{ingredient, measure}, ...]

        # data you can compute/fill later in app
        "minutes": 0,  # TheMealDB has no prep time; keep schema compatible
        "contributorId": contributor_uid,  # string UID from your list
        "n_steps": len(instructions.split("\n")) if instructions else 0,
        "n_ingredients": len(ingredients),

        # ratings/engagement (initialized)
        "ratingAvg": 0.0,
        "ratingCount": 0,
        "ratingBuckets": {"1":0,"2":0,"3":0,"4":0,"5":0},
        "popularity": 0,
        "lastInteractionAt": None,

        # search helpers
        "searchKeywords": build_search_keywords(name, category, area, tags),

        # provenance
        "source": "TheMealDB",
        "externalId": _clean(meal.get("idMeal")),
    }

    return doc


# ---------------------------
# Firestore uploader
# ---------------------------
def chunk_iterable(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]

def upload_meals(db, meals: List[Dict[str, Any]], id_prefix: str, merge: bool):
    """
    Upload normalized meals to /recipes/{id_prefix}{idMeal}, batched.
    """
    # Prepare documents
    to_write = []
    for m in meals:
        id_meal = _clean(m.get("idMeal"))
        if not id_meal:
            continue
        doc_id = f"{id_prefix}{id_meal}"
        doc = normalize_meal(m)
        to_write.append((doc_id, doc))

    print(f"Uploading {len(to_write)} recipes to /recipes ...")
    for batch in tqdm(list(chunk_iterable(to_write, 450)), desc="Firestore batches", unit="batch"):
        wb = db.batch()
        for doc_id, doc in batch:
            ref = db.collection("recipes").document(doc_id)
            if merge:
                wb.set(ref, doc, merge=True)
            else:
                wb.set(ref, doc)
        wb.commit()


# ---------------------------
# Main
# ---------------------------
def main():
    ap = argparse.ArgumentParser(description="Import TheMealDB JSON into Firestore /recipes")
    ap.add_argument("--in", dest="inp", required=True, help="Path to meals.json")
    ap.add_argument("--limit", type=int, default=None, help="Import at most N meals (default: all)")
    ap.add_argument("--id-prefix", type=str, default="", help="Prefix for recipe doc IDs (default: tmdb_)")
    ap.add_argument("--merge", action="store_true", help="Use merge=True for writes (default: overwrite doc)")
    args = ap.parse_args()

    # Load JSON
    with open(args.inp, "r", encoding="utf-8") as f:
        payload = json.load(f)

    if not isinstance(payload, dict) or "meals" not in payload or not isinstance(payload["meals"], list):
        raise SystemExit("Invalid input JSON: expected top-level object with key 'meals' as a list.")

    meals = payload["meals"]
    if args.limit is not None:
        meals = meals[: max(0, args.limit)]

    # Init Firestore + upload
    db = ensure_app()
    upload_meals(db, meals, id_prefix=args.id_prefix, merge=args.merge)
    print("Done.")

if __name__ == "__main__":
    main()

