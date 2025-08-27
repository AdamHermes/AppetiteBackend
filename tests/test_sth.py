import requests

# Firebase project info
API_KEY = "AIzaSyDZrVUaom1p8JajPlFGkMuoGXLHS1U9ieg"  # from Firebase console > Project settings > Web API key
email = "concac@gmail.com"
password = "123456"

# Step 1: Sign in with email/password using Firebase REST API
url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API_KEY}"
payload = {
    "email": email,
    "password": password,
    "returnSecureToken": True
}

res = requests.post(url, json=payload)
id_token = res.json().get("idToken")

print("Firebase ID Token:", id_token)

# Step 2: Use that token to call your FastAPI backend
backend_url = "http://127.0.0.1:8000/v1/auth/me"
headers = {"Authorization": f"Bearer {id_token}"}
resp = requests.get(backend_url, headers=headers)

print("Backend response:", resp.json())
