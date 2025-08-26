#!/usr/bin/env python3
import os
import ast
import math
import argparse
from collections import defaultdict
from datetime import datetime
from dateutil import parser as dateparser

import pandas as pd
from tqdm import tqdm

import firebase_admin
from firebase_admin import credentials, firestore

# ========== Helpers ==========
def parse_list_field(s):
    """Food.com CSV stores Python-like lists as strings: "['a','b']"."""
    if pd.isna(s):
        return []
    try:
        v = ast.literal_eval(s)
        if isinstance(v, list):
            return v
    except Exception:
        pass
    # fallback: split by comma
    return [x.strip() for x in str(s).split(",") if x.strip()]

def parse_nutrition(lst):
    """
    RAW_recipes nutrition is a list of floats:
    [calories, total_fat_PDV, sugar_PDV, sodium_PDV, protein_PDV, sat_fat_PDV, carbs_PDV]
    We'll keep a readable map; leave values as floats.
    """
    if not isinstance(lst, list) or len(lst) < 7:
        return {}
    keys = [
        "calories",
        "total_fat_PDV",
        "sugar_PDV",
        "sodium_PDV",
        "protein_PDV",
        "saturated_fat_PDV",
        "carbs_PDV",
    ]
    return {k: float(lst[i]) for i, k in enumerate(keys)}

def to_iso(dt_str):
    if pd.isna(dt_str) or str(dt_str).strip() == "":
        return None
    try:
        return dateparser.parse(str(dt_str)).replace(tzinfo=None).isoformat() + "Z"
    except Exception:
        return None

def chunk_iterable(iterable, size):
    for i in range(0, len(iterable), size):
        yield iterable[i:i+size]

def ensure_app():
    if not firebase_admin._apps:
        creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        if creds_path and os.path.isfile(creds_path):
            firebase_admin.initialize_app(credentials.Certificate(creds_path))
        else:
            firebase_admin.initialize_app()  # ADC
    return firestore.client()

# ========== Core Importers ==========
def import_recipes(db, recipes_csv, limit=None):
    df = pd.read_csv(recipes_csv)

    # Trim if requested
    if limit:
        df = df.head(limit)

    # Normalize columns we expect (robust to missing)
    expected_cols = {
        "id", "name", "minutes", "contributor_id", "submitted",
        "tags", "nutrition", "n_steps", "steps", "n_ingredients", "ingredients",
    }
    missing = expected_cols - set(df.columns)
    if missing:
        print(f"[WARN] Missing columns in recipes CSV: {sorted(missing)} (will skip those fields)")

    docs = []
    for _, r in df.iterrows():
        rid = str(int(r["id"])) if "id" in r and not pd.isna(r["id"]) else None
        if not rid:
            continue

        tags = parse_list_field(r.get("tags", []))
        steps = parse_list_field(r.get("steps", []))
        ingredients = parse_list_field(r.get("ingredients", []))
        nutrition = parse_nutrition(parse_list_field(r.get("nutrition", [])))

        doc = {
            "name": r.get("name", ""),
            "minutes": int(r.get("minutes", 0)) if not pd.isna(r.get("minutes", 0)) else 0,
            "contributorId": int(r.get("contributor_id")) if not pd.isna(r.get("contributor_id", None)) else None,
            "submitted": to_iso(r.get("submitted", None)),
            "tags": tags,
            "nutrition": nutrition,
            "n_steps": int(r.get("n_steps", 0)) if not pd.isna(r.get("n_steps", 0)) else 0,
            "steps": steps,
            "n_ingredients": int(r.get("n_ingredients", 0)) if not pd.isna(r.get("n_ingredients", 0)) else 0,
            "ingredients": ingredients,
            # denormalized metrics to be filled later
            "ratingAvg": 0.0,
            "ratingCount": 0,
            "ratingBuckets": {"1":0,"2":0,"3":0,"4":0,"5":0},
            "popularity": 0,
            "lastInteractionAt": None,
            # optional search field
            "searchKeywords": list({*(str(r.get("name","")).lower().split()), *[t.lower() for t in tags]}),
        }
        docs.append((rid, doc))

    # Firestore batch limit = 500 writes
    print(f"Uploading {len(docs)} recipes...")
    for batch_docs in tqdm(list(chunk_iterable(docs, 450))):
        batch = db.batch()
        for rid, data in batch_docs:
            ref = db.collection("recipes").document(rid)
            batch.set(ref, data, merge=True)
        batch.commit()

def import_interactions(db, interactions_csv, limit=None, make_global=False):
    df = pd.read_csv(interactions_csv)

    if limit:
        df = df.head(limit)

    # Expect columns: user_id, recipe_id, date, rating, review
    expected = {"user_id","recipe_id","date","rating","review"}
    missing = expected - set(df.columns)
    if missing:
        print(f"[WARN] Missing columns in interactions CSV: {sorted(missing)} (will skip those fields if used)")

    # Aggregate map for rating updates per recipe
    agg_counts = defaultdict(int)
    agg_sum = defaultdict(int)
    agg_buckets = defaultdict(lambda: defaultdict(int))
    last_date = defaultdict(lambda: None)

    # Prepare writes
    writes = []
    for _, r in df.iterrows():
        uid = str(int(r["user_id"])) if not pd.isna(r.get("user_id")) else None
        rid = str(int(r["recipe_id"])) if not pd.isna(r.get("recipe_id")) else None
        if not uid or not rid:
            continue

        rating = int(r["rating"]) if not pd.isna(r.get("rating")) else None
        review = None if pd.isna(r.get("review")) else str(r.get("review"))
        date_iso = to_iso(r.get("date"))
        interaction_id = f"{uid}_{rid}"  # stable id per user per recipe

        data = {
            "userId": uid,
            "rating": rating,
            "review": review,
            "date": date_iso,
            "type": "rating_review",
            "helpfulCount": 0,
            "recipeId": rid,  # handy for collectionGroup queries
        }

        # Write to recipe subcollection
        recipe_inter_ref = db.collection("recipes").document(rid)\
                             .collection("interactions").document(interaction_id)
        writes.append(("set", recipe_inter_ref, data))

        # Mirror to user subcollection
        user_inter_ref = db.collection("users").document(uid)\
                           .collection("interactions").document(interaction_id)
        writes.append(("set", user_inter_ref, {
            "recipeId": rid,
            "rating": rating,
            "review": review,
            "date": date_iso,
            "type": "rating_review",
        }))

        # Optional global mirror
        if make_global:
            global_ref = db.collection("interactions").document(interaction_id)
            writes.append(("set", global_ref, data))

        # Aggregation data
        if rating is not None:
            agg_counts[rid] += 1
            agg_sum[rid] += rating
            agg_buckets[rid][str(rating)] += 1
        if date_iso:
            prev = last_date[rid]
            if prev is None or date_iso > prev:
                last_date[rid] = date_iso

    # Commit in chunks
    print(f"Uploading {len(writes)} interaction writes...")
    for batch_writes in tqdm(list(chunk_iterable(writes, 450))):
        batch = db.batch()
        for op, ref, data in batch_writes:
            if op == "set":
                batch.set(ref, data, merge=True)
        batch.commit()

    # Update aggregates on recipes
    print("Updating per-recipe aggregates...")
    agg_updates = []
    for rid, cnt in agg_counts.items():
        s = agg_sum[rid]
        avg = round(s / max(cnt, 1), 3)
        buckets = {"1":0,"2":0,"3":0,"4":0,"5":0}
        buckets.update({k: int(v) for k, v in agg_buckets[rid].items()})
        update = {
            "ratingCount": int(cnt),
            "ratingAvg": float(avg),
            "ratingBuckets": buckets,
            "popularity": int(cnt),
            "lastInteractionAt": last_date[rid],
        }
        agg_updates.append((rid, update))

    for batch_updates in tqdm(list(chunk_iterable(agg_updates, 450))):
        batch = db.batch()
        for rid, update in batch_updates:
            ref = db.collection("recipes").document(rid)
            batch.set(ref, update, merge=True)
        batch.commit()

def main():
    parser = argparse.ArgumentParser(description="Import Food.com CSVs to Firestore.")
    parser.add_argument("--recipes_csv", required=True, help="Path to RAW_recipes.csv")
    parser.add_argument("--interactions_csv", required=True, help="Path to RAW_interactions.csv")
    parser.add_argument("--limit_recipes", type=int, default=None, help="Limit number of recipes (for testing)")
    parser.add_argument("--limit_interactions", type=int, default=None, help="Limit number of interactions (for testing)")
    parser.add_argument("--global_interactions", action="store_true", help="Also write to top-level /interactions")
    args = parser.parse_args()

    db = ensure_app()
    print("== Importing recipes ==")
    import_recipes(db, args.recipes_csv, limit=args.limit_recipes)
    print("== Importing interactions ==")
    import_interactions(
        db,
        args.interactions_csv,
        limit=args.limit_interactions,
        make_global=args.global_interactions
    )
    print("Done.")

if __name__ == "__main__":
    main()
