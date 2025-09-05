import clip
import torch
import numpy as np
from io import BytesIO
from PIL import Image
device = "cuda" if torch.cuda.is_available() else "cpu"
model, preprocess = clip.load("ViT-B/32", device=device)
from firebase_admin import firestore

# ------------------------
# Setup
# ------------------------

db = firestore.client()

def encode_image(pil_image: Image.Image):
    """Encode a PIL image into CLIP embedding"""
    image = preprocess(pil_image).unsqueeze(0).to(device)
    with torch.no_grad():
        features = model.encode_image(image)
    return features.cpu().numpy().flatten()


def get_all_recipe_embeddings():
    """Fetch all recipe embeddings from Firestore"""
    docs = db.collection("recipe_embeddings").stream()
    recipes = []
    for doc in docs:
        data = doc.to_dict()
        if "embedding" in data:
            recipes.append({
                "id": doc.id,
                "embedding": np.array(data["embedding"], dtype=np.float32)
            })
    return recipes


def get_recipe_details(recipe_id: str):
    """Fetch recipe metadata (name, thumbnail, etc.)"""
    doc = db.collection("recipes").document(recipe_id).get()
    if not doc.exists:
        return None
    data = doc.to_dict()
        
    data = doc.to_dict()
    data["id"] = recipe_id  # always include the id
    return data
