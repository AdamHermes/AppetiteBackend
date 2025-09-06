from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from pydantic import BaseModel
from typing import Optional,List
from firebase_admin import firestore
from app.auth import get_current_user, FirebaseUser
import cloudinary
import cloudinary.uploader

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
    name: Optional[str] = None
    bio: Optional[str] = None
    profileUrl: Optional[str] = None

@router.patch("/me", response_model=Profile)
def update_my_profile(
    update: ProfileUpdate,
    user: FirebaseUser = Depends(get_current_user)
):
    update_data = {k: v for k, v in update.dict().items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=400, detail="No fields to update")
    user_ref = db.collection("users").document(user.uid)
    user_ref.set(update_data, merge=True)
    return get_user_info(uid=user.uid)

@router.post("/me/photo", response_model=Profile)
async def upload_my_profile_photo(
    file: UploadFile = File(...),
    user: FirebaseUser = Depends(get_current_user)
):
    """
    Upload a profile photo to Cloudinary and update profileUrl in Firestore.
    """

    # Read file content
    contents = await file.read()

    # Upload to Cloudinary
    result = cloudinary.uploader.upload(
        contents,
        public_id=f"profile_photos/user_{user.uid}_profile",
        overwrite=True,
        resource_type="image"
    )
    image_url = result.get("secure_url")

    if not image_url:
        raise HTTPException(status_code=500, detail="Image upload failed")

    # Update Firestore user profile
    user_ref = db.collection("users").document(user.uid)
    user_ref.set({"profileUrl": image_url}, merge=True)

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
