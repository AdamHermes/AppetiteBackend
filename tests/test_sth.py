import firebase_admin
from firebase_admin import credentials, firestore
from collections import Counter

# Initialize Firebase Admin
cred = credentials.Certificate("./app/serviceAccount.json")  # path to your Firebase service account key
firebase_admin.initialize_app(cred)

db = firestore.client()

# Get all recipes
recipes_ref = db.collection("recipes")
docs = recipes_ref.stream()

# Collect all areas
areas = []
for doc in docs:
    data = doc.to_dict()
    if "area" in data:
        areas.append(data["area"])

# Count recipes per area
area_counts = Counter(areas)

# Print counts
print("Recipe counts by area:")
for area, count in area_counts.items():
    print(f"{area}: {count}")
