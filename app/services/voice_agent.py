import time
from fastapi import Request, UploadFile, File
import tempfile
from loguru import logger
from app.services.gemini_api import gemini_classify_intent, gemini_answer
from app.services.recipes import (
    get_next_step, get_previous_step, get_step
)
import numpy as np
import soundfile as sf


KEYWORDS = {
    "next": ["next", "tiếp", "tiếp theo"],
    "previous": ["previous", "back", "quay lại", "trước"],
    "repeat": ["repeat", "again", "nhắc lại", "lặp lại"],
}

async def voice_agent_inference(
    request: Request,
    recipe_id: str,
    current_step: int,
    file: UploadFile = File(...)
):
    start_time = time.perf_counter()

    # 1. STT
    text = await transcribe_audio(request, file)

    # 2. Intent Detection
    intent = await detect_intent(text)

    # 3. Handle intent
    if intent == "next":
        response_text = get_next_step(recipe_id, current_step)
    elif intent == "previous":
        response_text = get_previous_step(recipe_id, current_step)
    elif intent == "repeat":
        response_text = get_step(recipe_id, current_step)
    elif intent == "question":
        response_text = await gemini_answer(recipe_id, text, current_step)
    else:
        elapsed = time.perf_counter() - start_time
        logger.info(f"[voice_agent] Took {elapsed:.2f} sec (intent=noise)")
        return {"intent": "noise", "text_response": "", "elapsed_time": elapsed}

    elapsed = time.perf_counter() - start_time
    logger.info(f"[voice_agent] Took {elapsed:.2f} sec (intent={intent})")

    return {
        "intent": intent,
        "text_response": response_text,
    }
    

async def transcribe_audio(request: Request, file: UploadFile) -> str:
    start_time = time.perf_counter()
    model = request.app.state.whisper

    if not await is_audio_non_silent(file):
        logger.info("Audio is silent → skipping STT")
        return ""

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    logger.info(f"Transcribing {tmp_path}")
    result = model.transcribe(tmp_path)

    elapsed = time.perf_counter() - start_time
    logger.info(f"[transcribe_audio] Took {elapsed:.2f} sec")
    return result["text"].strip()

async def detect_intent(text: str) -> str:
    """
    Detect user intent from STT text.
    Returns: "next" | "previous" | "repeat" | "question" | "noise"
    """

    if not text or text.strip() == "":
        return "noise"

    lower_text = text.lower().strip()
    logger.info(f"Detecting intent for: {lower_text}")

    # 1. Rule-based detection
    for intent, keywords in KEYWORDS.items():
        if any(kw in lower_text for kw in keywords):
            logger.info(f"Rule-based classification")
            return intent

    # 2. If text ends with '?' or looks like a question → "question"
    if "?" in lower_text or lower_text.startswith(("what", "how", "tại sao", "làm sao", "có thể")):
        return "question"

    # 3. Fallback to Gemini zero-shot classification
    logger.info(f"Gemini classification")
    intent = await gemini_classify_intent(lower_text)

    return intent 

async def is_audio_non_silent(file: UploadFile, silence_threshold: float = 0.01) -> bool:
    """
    Quick check if uploaded audio has any speech-like signal.
    Returns False if essentially silence/noise.
    """
    data = await file.read()
    file.file.seek(0)  # rewind so Whisper can still read later

    # Decode with soundfile
    try:
        with sf.SoundFile(file.file) as f:
            audio = f.read(dtype="float32")
            # Collapse to mono if stereo
            if audio.ndim > 1:
                audio = np.mean(audio, axis=1)

        rms = np.sqrt(np.mean(audio**2))
        return rms > silence_threshold
    except Exception as e:
        logger.warning(f"Failed to analyze audio: {e}")
        return True  # fallback: assume not silent
