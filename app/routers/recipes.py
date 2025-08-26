# routers/recipes.py
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query
import firebase_admin
from firebase_admin import firestore

from app.auth import get_current_user, FirebaseUser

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
    next_token = page_docs[-1].get("id") if (has_more and page_docs) else None

    return {"items": items, "nextPageToken": next_token}


@router.get("/me")
def my_recipes(
    limit: int = Query(20, ge=1, le=100),
    page_token: Optional[str] = None,
    user: FirebaseUser = Depends(get_current_user),
):
    """Convenience endpoint: current user's recipes (uses Firebase auth)."""
    return recipes_by_contributor(user.uid, limit=limit, page_token=page_token)
