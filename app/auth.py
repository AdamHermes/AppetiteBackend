# app/auth.py
from __future__ import annotations
from typing import Optional
import os, json, logging
from pathlib import Path

from fastapi import Depends, Header, HTTPException, status
from firebase_admin import auth, credentials
import firebase_admin

# --- Load .env early (so GOOGLE_APPLICATION_CREDENTIALS is visible) ---
try:
    # install: pip install python-dotenv
    from dotenv import load_dotenv
    load_dotenv()  # loads .env from project root if present
except Exception:
    pass

logger = logging.getLogger("auth")
logger.setLevel(logging.INFO)

# --- Strict Firebase Admin initialization (no silent fallback) ---
if not firebase_admin._apps:
    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not creds_path:
        raise RuntimeError(
            "GOOGLE_APPLICATION_CREDENTIALS is not set. "
            "Point it at your serviceAccount.json."
        )

    cred_file = Path(creds_path)
    if not cred_file.is_file():
        raise RuntimeError(
            f"GOOGLE_APPLICATION_CREDENTIALS points to a missing file: {cred_file}"
        )

    # (Optional) read project_id from the JSON for visibility
    try:
        with cred_file.open("r", encoding="utf-8") as f:
            sa = json.load(f)
        project_id = sa.get("project_id")
    except Exception as e:
        raise RuntimeError(f"Failed to read service account JSON: {e}")

    if not project_id:
        raise RuntimeError(
            f"Service account JSON has no 'project_id': {cred_file}"
        )

    # Initialize with the certificate; passing projectId makes it explicit
    firebase_admin.initialize_app(
        credentials.Certificate(str(cred_file)),
        {"projectId": project_id}
    )
    logger.info(f"Firebase Admin initialized for project: {project_id}")

# --- Simple user container ---
class FirebaseUser:
    def __init__(self, uid: str, email: Optional[str], claims: dict):
        self.uid = uid
        self.email = email
        self.claims = claims

# --- Dependency to verify ID token ---
async def get_current_user(
    authorization: Optional[str] = Header(default=None),
) -> FirebaseUser:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer token",
        )

    id_token = authorization.split(" ", 1)[1]
    try:
        decoded = auth.verify_id_token(id_token, check_revoked=True)
        return FirebaseUser(
            uid=decoded["uid"],
            email=decoded.get("email"),
            claims=decoded,
        )
    except auth.RevokedIdTokenError:
        logger.warning("Token revoked")
        raise HTTPException(status_code=401, detail="Token revoked")
    except auth.ExpiredIdTokenError:
        logger.warning("Token expired")
        raise HTTPException(status_code=401, detail="Token expired")
    except Exception as e:
        logger.exception("verify_id_token failed")
        raise HTTPException(status_code=401, detail="Invalid or expired token")