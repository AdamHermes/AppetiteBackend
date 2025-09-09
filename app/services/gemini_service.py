import os
import google.generativeai as genai
from loguru import logger

# Configure Gemini
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

VALID_INTENTS = ["next", "previous", "repeat", "question", "noise"]


async def gemini_classify_intent(text: str) -> str:
    """
    Use Gemini to classify user text into: (next | previous | repeat | question | noise)
    """

    logger.info(f"Gemini intent classification for: {text}")

    prompt = f"""
    You are an intent classification assistant for a cooking voice agent.
    Classify the user's utterance into exactly one of these categories:
    - next
    - previous
    - repeat
    - question
    - noise (anything irrelevant, unclear, or small talk)

    User said: "{text}"

    Return only the label.
    """

    try:
        model = genai.GenerativeModel("gemini-2.5-flash")  # free-tier model
        response = model.generate_content(prompt)
        label = response.text.strip().lower()

        if label in VALID_INTENTS:
            return label
        else:
            return "noise"

    except Exception as e:
        logger.error(f"Gemini classify intent failed: {e}")
        return "noise"
