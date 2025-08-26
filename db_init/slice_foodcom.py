#!/usr/bin/env python3
"""
Slice Food.com dataset:
- Take first N recipes from RAW_recipes.csv
- Keep only interactions for those recipe ids from RAW_interactions.csv

Usage:
  python slice_foodcom.py \
    --recipes RAW_recipes.csv \
    --interactions RAW_interactions.csv \
    --out_recipes recipes_100.csv \
    --out_interactions interactions_100.csv \
    --n 100
"""
import argparse
import pandas as pd
from pathlib import Path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recipes", required=True, help="Path to RAW_recipes.csv")
    ap.add_argument("--interactions", required=True, help="Path to RAW_interactions.csv")
    ap.add_argument("--out_recipes", default="recipes_100.csv", help="Output CSV for sliced recipes")
    ap.add_argument("--out_interactions", default="interactions_100.csv", help="Output CSV for sliced interactions")
    ap.add_argument("--n", type=int, default=100, help="Number of recipes to keep (default: 100)")
    ap.add_argument("--chunksize", type=int, default=200_000, help="Chunk size for reading interactions")
    args = ap.parse_args()

    recipes_path = Path(args.recipes)
    interactions_path = Path(args.interactions)

    # 1) Load first N recipes (keep original order in file)
    print(f"[1/3] Reading recipes from {recipes_path} ...")
    recipes_df = pd.read_csv(recipes_path)
    recipes_small = recipes_df.head(args.n).copy()

    # Make sure 'id' exists
    if "id" not in recipes_small.columns:
        raise ValueError("Column 'id' not found in recipes CSV.")

    # Save the sliced recipes
    print(f"[2/3] Writing {len(recipes_small)} recipes → {args.out_recipes}")
    recipes_small.to_csv(args.out_recipes, index=False)

    # Build set of selected recipe ids (as ints to match interactions dtype)
    recipe_ids = set(pd.to_numeric(recipes_small["id"], errors="coerce").dropna().astype(int).tolist())
    print(f"Selected recipe ids: {len(recipe_ids)}")

    # 2) Stream-filter interactions by recipe_id (RAM-friendly)
    if not interactions_path.exists():
        raise FileNotFoundError(f"{interactions_path} not found.")

    print(f"[3/3] Filtering interactions from {interactions_path} (chunksize={args.chunksize}) ...")
    filtered_chunks = []
    kept_rows = 0

    # We only need these columns to keep output small, but you can drop 'usecols' if you want all cols
    usecols = ["user_id", "recipe_id", "date", "rating", "review"]

    for chunk in pd.read_csv(interactions_path, chunksize=args.chunksize, usecols=usecols):
        # Ensure consistent dtype for comparison
        chunk["recipe_id"] = pd.to_numeric(chunk["recipe_id"], errors="coerce").astype("Int64")
        mask = chunk["recipe_id"].isin(recipe_ids)
        keep = chunk.loc[mask]
        kept_rows += len(keep)
        filtered_chunks.append(keep)

        # Optional: live progress print
        print(f"  kept so far: {kept_rows:,}", end="\r")

    interactions_small = pd.concat(filtered_chunks, ignore_index=True) if filtered_chunks else pd.DataFrame(columns=usecols)

    # Write filtered interactions
    print(f"\nDone filtering. Writing {len(interactions_small)} interactions → {args.out_interactions}")
    interactions_small.to_csv(args.out_interactions, index=False)

    print("✅ Finished.")

if __name__ == "__main__":
    main()
