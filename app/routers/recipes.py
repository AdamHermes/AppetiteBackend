# routers/recipes.py
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query
import firebase_admin
from firebase_admin import firestore

from app.auth import get_current_user, FirebaseUser
from app.utils.search import fuzzy_filter
from fastapi import status

# --- Firestore init (safe even if already initialized elsewhere) ---
if not firebase_admin._apps:
    firebase_admin.initialize_app()
db = firestore.client()

router = APIRouter(prefix="/api/v1/recipes", tags=["recipes"])


def _doc_to_public_recipe(doc_snap) -> Dict[str, Any]:
    """Convert Firestore snapshot to public shape (attach id)."""
    d = doc_snap.to_dict() or {}
    d["id"] = doc_snap.id
    return d


def _validate_positive_limit(limit: int, max_limit: int = 100) -> int:
    limit = max(1, min(limit, max_limit))
    return limit


@router.get("/by-contributor/{uid}")
def recipes_by_contributor(
    uid: str,
    limit: int = Query(20, ge=1, le=100, description="Max items to return (1..100)"),
    page_token: Optional[str] = Query(None, description="Document ID cursor for next page"),
) -> Dict[str, Any]:
    """
    List recipes for a given contributor uid.
    Cursor-based pagination using document ID (__name__).
    Response:
    {
      "items": [ {recipe...}, ... ],
      "nextPageToken": "docId" | null
    }
    """
    limit = _validate_positive_limit(limit)

    # Base query: equality filter + order by __name__ (document ID)
    q = (db.collection("recipes")
            .where("contributorId", "==", uid)
            .order_by("__name__")
            .limit(limit + 1))  # fetch one extra to know if there's a next page

    # If a page_token is provided, validate it and start after it
    if page_token:
        # Optional sanity check: ensure the token doc exists & matches same contributor
        token_ref = db.collection("recipes").document(page_token)
        token_snap = token_ref.get()
        if not token_snap.exists:
            raise HTTPException(status_code=400, detail="Invalid page_token (doc not found).")
        tok = token_snap.to_dict() or {}
        if tok.get("contributorId") != uid:
            raise HTTPException(status_code=400, detail="page_token does not belong to this contributor.")
        q = q.start_after(token_snap)

    docs = list(q.stream())
    has_more = len(docs) > limit
    page_docs = docs[:limit]

    items = [_doc_to_public_recipe(s) for s in page_docs]
    next_token = page_docs[-1].id if (has_more and page_docs) else None

    return {"items": items, "nextPageToken": next_token}


@router.get("/me")
def my_recipes(
    limit: int = Query(20, ge=1, le=100),
    page_token: Optional[str] = None,
    user: FirebaseUser = Depends(get_current_user),
):
    """Convenience endpoint: current user's recipes (uses Firebase auth)."""
    return recipes_by_contributor(user.uid, limit=limit, page_token=page_token)

@router.get("/{id}")
def get_recipe(
    id: str,
) -> Dict[str, Any]:
    """
    Get a single recipe by Firestore document ID.

    Response shape:
    {
      "id": "<doc id>",
      ...<other recipe fields>...
    }
    """
    snap = db.collection("recipes").document(id).get()
    if not snap.exists:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")

    # Reuse the shared mapper to attach `id` and keep a consistent shape
    recipe = _doc_to_public_recipe(snap)
    return recipe

@router.get("/search")
def search_recipes(
    name: Optional[str] = Query(
        None, description="Recipe name to search (fuzzy matching)"
    ),
    sort: Optional[str] = Query(
        None, regex="^(popularity|rating)$", description="Sort results by popularity or rating"
    ),
    categories: Optional[List[str]] = Query(
        None, description="Category tags to match (repeat param for multiple)"
    ),
    areas: Optional[List[str]] = Query(
        None, description="Area/cuisine tags to match (repeat param for multiple)"
    ),
    minutes_bucket: Optional[str] = Query(
        None, regex="^(quick|short|medium|long)$", description="Time to cook: quick(<=15), short(<=30), medium(<=45), long(>60)"
    ),
    limit: int = Query(20, ge=1, le=100, description="Max items to return"),
    page_token: Optional[str] = Query(None, description="Document ID cursor for next page"),
    fuzzy_threshold: int = Query(60, ge=0, le=100, description="Fuzzy match threshold (0-100)"),
    enable_fuzzy: bool = Query(True, description="Enable fuzzy search for name parameter")
) -> Dict[str, Any]:
    """
    Search recipes by name (fuzzy matching) and filter by metadata.
    Returns:
      { "items": [...], "nextPageToken": "docId" | None }
    """

    limit = _validate_positive_limit(limit)

    coll = db.collection("recipes")

    q = coll

    used_name_search = False
    if name:
        search_terms = name.strip().lower().split()
        if search_terms:
            q = q.where("searchKeywords", "array_contains_any", search_terms[:10])  # Firestore limit: 10 values
            used_name_search = True

    if categories:
        cats = [c.strip() for c in categories if c and c.strip()]
        if cats:
            if len(cats) == 1:
                q = q.where("category", "==", cats[0])
            else:
                q = q.where("category", "in", cats[:10])  # Firestore limit: 10 values

    if areas:
        area_list = [a.strip() for a in areas if a and a.strip()]
        if area_list:
            if len(area_list) == 1:
                q = q.where("area", "==", area_list[0])
            else:
                q = q.where("area", "in", area_list[:10])  

    if minutes_bucket:
        if minutes_bucket == "quick":
            q = q.where("minutes", "<=", 15)
        elif minutes_bucket == "short":
            q = q.where("minutes", "<=", 30)
        elif minutes_bucket == "medium":
            q = q.where("minutes", "<=", 45)
        elif minutes_bucket == "long":
            q = q.where("minutes", ">", 60)


    ordered = False
    if minutes_bucket:
        q = q.order_by("minutes", direction=firestore.Query.ASCENDING)
        ordered = True

    if sort == "popularity":
        # If minutes ordering is present, this becomes a secondary order_by (requires composite index)
        q = q.order_by("popularity", direction=firestore.Query.DESCENDING)
        ordered = True
    elif sort == "rating":
        q = q.order_by("ratingAvg", direction=firestore.Query.DESCENDING)
        ordered = True

    if not ordered and not used_name_search:
        q = q.order_by("__name__")

    if page_token:
        token_ref = coll.document(page_token)
        token_snap = token_ref.get()
        if not token_snap.exists:
            raise HTTPException(status_code=400, detail="Invalid page_token (doc not found).")
        q = q.start_after(token_snap)

    # Decide fetch size: overfetch when fuzzy is enabled to improve ranking
    fetch_size = (limit * 3 + 1) if (name and enable_fuzzy and fuzzy_threshold > 0 and not sort) else (limit + 1)
    docs = list(q.limit(fetch_size).stream())

    items = [_doc_to_public_recipe(s) for s in docs]

    if name and enable_fuzzy and fuzzy_threshold > 0 and not sort:
        items = fuzzy_filter(items, name, fuzzy_threshold, limit)
    else:
        items = items[:limit]

    # Next token: align with user-visible items when fuzzy is active (no sort); otherwise use raw batch
    if name and enable_fuzzy and fuzzy_threshold > 0 and not sort:
        next_token = items[-1]["id"] if len(items) == limit else None
    else:
        next_token = docs[-1].id if len(docs) == fetch_size else None

    return {"items": items, "nextPageToken": next_token}