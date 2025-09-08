from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
import os
from app.routers import recipes, auth, debug, comments, user, searchSimRecipe #, feed
import app.Cloudinary_Config

app = FastAPI(title="Appetite App", version="1.0.0")

allowed = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in allowed],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(recipes.router)
app.include_router(searchSimRecipe.router)
app.include_router(debug.router)
app.include_router(user.router)
#app.include_router(feed.router)
app.include_router(comments.router)
