from fastapi import APIRouter, UploadFile, File, Request
from app.services.voice_agent import transcribe_audio
# from app.services.tts_service import synthesize_speech
# from app.services.intent_service import detect_intent
# from app.services.recipe_service import get_next_step, get_previous_step, get_step
# from app.services.gemini_service import gemini_answer

router = APIRouter(prefix="/api/v1/voice-agent", tags=["voice-agent"])


@router.post("/{recipe_id}")
async def voice_agent(
    request: Request,
    recipe_id: str,
    current_step: int,
    file: UploadFile = File(...)
):
    ...