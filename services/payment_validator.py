import os
import logging
import json
import io
from PIL import Image
from google import genai
from google.genai import types
from typing import Dict, Any

logger = logging.getLogger("GoogleSpaAgent.PaymentValidator")

# Constants
REQUIRED_NAME_SUBSTRING = "edith med"
REQUIRED_PHONE_TAIL = "083"
REQUIRED_AMOUNT = 10.0

async def validate_yape_image(image_bytes: bytes) -> Dict[str, Any]:
    """
    Validates a Yape payment screenshot using Google Gen AI SDK (Gemini 2.0).
    """
    try:
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            return {"status": "ERROR", "message_for_agent": "System configuration error (API Key missing)."}

        client = genai.Client(api_key=api_key)
        
        # Load Image
        try:
            image_stream = io.BytesIO(image_bytes)
            image = Image.open(image_stream)
        except Exception as e:
            logger.error(f"Failed to load image: {e}")
            return {"status": "INVALID_IMAGE", "message_for_agent": "The file provided is not a valid image."}

        prompt = """
        Analyze this image and determine if it is a "Yape" payment receipt.
        Extract the following information in JSON format:
        {
            "is_yape_receipt": boolean,
            "amount": float,
            "beneficiary": string,
            "phone_last_3": string
        }
        
        If it is not a Yape receipt, set "is_yape_receipt" to false.
        "beneficiary" is the name of the receiver.
        "phone_last_3" is the last 3 digits of the visible phone number.
        """

        logger.info("Sending image to Gemini (google-genai SDK)...")
        
        response = client.models.generate_content(
            model='gemini-3-flash-preview',
            # User instructions said: Use 'gemini-3-flash-preview'. I will follow instructions regardless of naming weirdness.
            contents=[prompt, image],
            config=types.GenerateContentConfig(
                response_mime_type="application/json"
            )
        )
        
        # Parse Response
        try:
            text_resp = response.text
            logger.info(f"Gemini Response: {text_resp}")
            data = json.loads(text_resp)
        except Exception as e:
            logger.error(f"Failed to parse Gemini response: {e}")
            return {"status": "ERROR", "message_for_agent": "Error analyzing image content."}

        # Business Logic
        if not data.get("is_yape_receipt"):
            return {
                "status": "INVALID_IMAGE",
                "message_for_agent": "The image provided does not appear to be a valid Yape receipt.",
                "amount_detected": 0.0
            }
            
        detected_amount = float(data.get("amount", 0.0))
        detected_name = data.get("beneficiary", "") or ""
        detected_phone = str(data.get("phone_last_3", "")) or ""
        
        # 1. Beneficiary Check
        if REQUIRED_NAME_SUBSTRING not in detected_name.lower():
             return {
                "status": "INVALID_DATA",
                "message_for_agent": f"Receipt beneficiary mismatch. Detected: '{detected_name}'. Expected: 'Edith Med...'.",
                "amount_detected": detected_amount
            }
             
        # 2. Phone Check
        if REQUIRED_PHONE_TAIL not in detected_phone:
             return {
                "status": "INVALID_DATA",
                "message_for_agent": f"Receipt phone mismatch. Detected tail: '{detected_phone}'. Expected: '{REQUIRED_PHONE_TAIL}'.",
                "amount_detected": detected_amount
            }
            
        # 3. Amount Check
        if detected_amount < REQUIRED_AMOUNT:
            missing = REQUIRED_AMOUNT - detected_amount
            return {
                "status": "PARTIAL_PAYMENT",
                "message_for_agent": f"Payment incomplete. Received S/. {detected_amount:.2f}, required S/. {REQUIRED_AMOUNT:.2f}. Missing S/. {missing:.2f}.",
                "amount_detected": detected_amount
            }
        elif detected_amount > REQUIRED_AMOUNT:
            excess = detected_amount - REQUIRED_AMOUNT
            return {
                "status": "PAYMENT_EXCESS",
                "message_for_agent": f"Payment confirmed with excess. Received S/. {detected_amount:.2f}, required S/. {REQUIRED_AMOUNT:.2f}. Excess S/. {excess:.2f}.",
                "amount_detected": detected_amount
            }
        else:
             return {
                "status": "PAYMENT_CONFIRMED",
                "message_for_agent": f"Payment valid and confirmed. Received S/. {detected_amount:.2f}.",
                "amount_detected": detected_amount
            }

    except Exception as e:
        logger.error(f"Validation critical failure: {e}")
        return {"status": "ERROR", "message_for_agent": "Internal system error during validation."}
