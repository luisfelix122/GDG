import os
import logging
from google import genai
from google.genai import types

logger = logging.getLogger("GoogleSpaAgent.Transcriber")

async def transcribe_audio(audio_bytes: bytes) -> str:
    """
    Transcribes audio bytes to text using Gemini 3 Flash Preview.
    Returns the transcribed text or '[NO_SPEECH]' if unintelligible.
    """
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        logger.error("GOOGLE_API_KEY not set")
        return "[NO_SPEECH]"

    client = genai.Client(api_key=api_key)

    system_instruction = "You are a transcriber. Transcribe the following user audio exactly into Spanish text. Do not add descriptions like 'The user says'. Just output the text. If the audio is unintelligible or silence, output '[NO_SPEECH]'."

    try:
        # Create the content part for the audio
        # Gemini API supports audio/ogg and other formats. WhatsApp sends OGG Opus.
        # We pass the bytes directly.
        
        response = client.models.generate_content(
            model='gemini-3-flash-preview',
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part(text=system_instruction),
                        types.Part(
                            inline_data=types.Blob(
                                mime_type="audio/ogg", 
                                data=audio_bytes
                            )
                        )
                    ]
                )
            ]
        )
        
        text = response.text.strip()
        return text

    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        return "[NO_SPEECH]"
