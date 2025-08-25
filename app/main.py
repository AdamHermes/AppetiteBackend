from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
import os
from app.auth import get_current_user, FirebaseUser
from app.debug import router as debug_router


app = FastAPI(title="Auth Demo", version="1.0.0")
app.include_router(debug_router)

allowed = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/v1/healthz")
def healthz():
    return {"ok": True}


@app.get("/v1/auth/me")
def me(user: FirebaseUser = Depends(get_current_user)):
    # Return minimal profile (never trust client-sent user IDs)
    print("Oh year!")
    return {
        "uid": user.uid,
        "email": user.email,
        "provider": user.claims.get("firebase", {}).get("sign_in_provider"),
    }