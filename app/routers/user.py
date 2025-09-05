from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional,List
from firebase_admin import firestore
from app.auth import get_current_user, FirebaseUser
router = APIRouter(prefix="/api/v1/user", tags=["User"])

db = firestore.Client()

# Response model
class Profile(BaseModel):
    profileUrl: Optional[str] = None
    id: str
    name: str
    email: Optional[str] = None
    bio: Optional[str] = None
    recipesCount: int = 0


@router.get("/info/{uid}", response_model=Profile)
def get_user_info(uid: str):
    """Fetch user info by UID"""
    user_ref = db.collection("users").document(uid)
    doc = user_ref.get()

    if not doc.exists:
        raise HTTPException(status_code=404, detail="User not found")

    user_data = doc.to_dict() or {}

    # Count recipes created by this user
    recipes = (
        db.collection("recipes")
        .where("contributorId", "==", uid)
        .stream()
    )
    recipe_count = sum(1 for _ in recipes)

    return Profile(
        id=uid,
        name=user_data.get("name", "Unknown"),
        email=user_data.get("email"),
        bio=user_data.get("bio"),
        profileUrl=user_data.get("profileUrl"),
        recipesCount=recipe_count
    )


@router.get("/me", response_model=Profile)
def get_my_user_info(user: FirebaseUser = Depends(get_current_user)):
    """Fetch info for the currently authenticated user"""
    return get_user_info(uid=user.uid)


class ProfileCreate(BaseModel):
    name: str
    email: str

@router.post("/me", response_model=Profile)
def create_my_profile(
    profile: ProfileCreate,
    user: FirebaseUser = Depends(get_current_user)
):
    """
    Create user profile after signup.
    """
    user_ref = db.collection("users").document(user.uid)
    user_data = {
        "uid": user.uid,                
        "name": profile.name,
        "email": profile.email,
        "profileUrl": None,
        "bio": "",
        "savedRecipes": []
    }
    user_ref.set(user_data, merge=True)
    return get_user_info(uid=user.uid)

class ProfileUpdate(BaseModel):
    profileUrl: Optional[str] = None
    bio: Optional[str] = None

@router.patch("/me", response_model=Profile)
def update_my_profile(
    update: ProfileUpdate,
    user: FirebaseUser = Depends(get_current_user)
):
    """
    Update profile photo and bio.
    """
    user_ref = db.collection("users").document(user.uid)
    update_data = {k: v for k, v in update.dict().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No data to update")
    user_ref.set(update_data, merge=True)
    return get_user_info(uid=user.uid)

@router.get("/all", response_model=List[Profile])
def get_all_users():
    """
    Fetch all users from the database.
    """
    users_ref = db.collection("users").stream()
    users = []

    for doc in users_ref:
        user_data = doc.to_dict() or {}
        uid = doc.id

        # Count recipes created by this user
        recipes = (
            db.collection("recipes")
            .where("contributorId", "==", uid)
            .stream()
        )
        recipe_count = sum(1 for _ in recipes)

        users.append(
            Profile(
                id=uid,
                name=user_data.get("name", "Unknown"),
                email=user_data.get("email"),
                bio=user_data.get("bio"),
                profileUrl=user_data.get("profileUrl"),
                recipesCount=recipe_count,
            )
        )

    return users
