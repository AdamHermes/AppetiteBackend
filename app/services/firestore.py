from google.cloud import firestore

def get_client():
    return firestore.Client()

def save_recipe(uid: str, data: dict) -> str:
    db = get_client()
    doc = db.collection("users").document(uid).collection("recipes").document()
    doc.set(data)
    return doc.id