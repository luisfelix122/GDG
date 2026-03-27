import asyncio
import json
import os
import logging
import httpx
import time
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from google import genai
from google.genai import types

# --- Configuration ---
BASE_URL_CHAT = "http://127.0.0.1:8000/chat"
BASE_URL_DEBUG = "http://127.0.0.1:8000/debug/simulate-payment"
TEST_CASES_FILE = "tests/test_cases.json"
LOGS_DIR = "tests/logs"
MOCK_IMAGE_PATH = "tests/mock_payment.jpg"
MAX_TURNS = 12

# Configure Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("TestRunner")

# --- Setup ---
os.makedirs(LOGS_DIR, exist_ok=True)

def create_mock_image():
    """Creates a dummy valid Yape payment image for testing."""
    if not os.path.exists(MOCK_IMAGE_PATH):
        img = Image.new('RGB', (400, 800), color=(112, 48, 160))
        d = ImageDraw.Draw(img)
        d.text((50, 50), "Yapeaste!", fill=(255, 255, 255))
        d.text((50, 100), "S/ 10.00", fill=(255, 255, 255))
        d.text((50, 150), "Edith Med", fill=(255, 255, 255))
        d.text((50, 200), "987654083", fill=(255, 255, 255))
        d.text((50, 250), "05 ene 2026 - 03:00 pm", fill=(255, 255, 255))
        img.save(MOCK_IMAGE_PATH)
        logger.info(f"Created mock payment image at {MOCK_IMAGE_PATH}")

create_mock_image()

# --- User Simulator ---
class UserSimulator:
    def __init__(self, goal: str, persona: str):
        self.goal = goal
        self.persona = persona
        self.api_key = os.getenv("GOOGLE_API_KEY")
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY is not set.")
        self.client = genai.Client(api_key=self.api_key)
        self.chat_history = []
    
    def generate_reply(self, bot_last_message: str | None) -> str:
        """
        Generates the next user message based on conversation history.
        """
        system_instruction = f"""
        You are a customer of a Beauty Salon interacting with a Chatbot via WhatsApp.
        
        YOUR GOAL: {self.goal}
        YOUR PERSONA: {self.persona}
        
        INSTRUCTIONS:
        1. React naturally to the bot's responses.
        2. Keep messages short and casual, like in WhatsApp.
        3. If the bot confirms your appointment or solves your problem, say goodbye and stop.
        4. If the bot asks for a payment screenshot/Yape, simply output the exact tag: [SEND_MOCK_IMAGE].
        5. Do not hallucinate external actions. Just type what you would say.
        
        Current Context:
        Bot just said: "{bot_last_message}"
        """
        
        contents = []
        for role, text in self.chat_history:
            contents.append(types.Content(role=role, parts=[types.Part(text=text)]))
            
        if bot_last_message:
            contents.append(types.Content(role="model", parts=[types.Part(text=bot_last_message)]))
        
        prompt = system_instruction + "\n\nYour response:"
        
        # Retry with exponential backoff
        for attempt in range(3):
            try:
                response = self.client.models.generate_content(
                    model='gemini-3.1-pro-preview', 
                    contents=prompt
                )
                user_msg = response.text.strip()
                
                if bot_last_message:
                    self.chat_history.append(("model", bot_last_message))
                self.chat_history.append(("user", user_msg))
                
                return user_msg
            except Exception as e:
                logger.warning(f"Simulator attempt {attempt+1} failed: {e}")
                time.sleep(2 * (attempt + 1))
        
        return "Error in Simulator"

# --- Test Runner ---
async def run_test_case(test_case: dict):
    case_id = test_case["id"]
    name = test_case["name"]
    goal = test_case["goal"]
    persona = test_case["user_persona"]
    
    logger.info(f"--> Starting Test Message: {case_id} - {name}")
    
    simulator = UserSimulator(goal, persona)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_id = f"test_{case_id}_{timestamp}"
    
    transcript = [f"TEST CASE: {case_id} - {name}", f"GOAL: {goal}", f"PERSONA: {persona}", "-"*20]
    
    user_msg = simulator.generate_reply(None)
    bot_msg = ""
    
    async with httpx.AsyncClient() as client:
        for turn in range(MAX_TURNS):
            transcript.append(f"User: {user_msg}")
            logger.info(f"[{case_id}] User: {user_msg}")
            
            # ACTION
            try:
                if "[SEND_MOCK_IMAGE]" in user_msg:
                     with open(MOCK_IMAGE_PATH, "rb") as f:
                        files = {"file": ("payment.jpg", f, "image/jpeg")}
                        data = {"phone_number": session_id}
                        resp = await client.post(BASE_URL_DEBUG, data=data, files=files, timeout=300.0)
                        if resp.status_code == 200:
                            json_resp = resp.json()
                            bot_msg = json_resp.get("agent_reply", "")
                        else:
                            bot_msg = f"[System Error: {resp.text}]"
                else:
                    payload = {"user_message": user_msg, "session_id": session_id}
                    resp = await client.post(BASE_URL_CHAT, json=payload, timeout=300.0)
                    if resp.status_code == 200:
                        json_resp = resp.json()
                        bot_msg = json_resp.get("response", "")
                    else:
                        bot_msg = f"[System Error: {resp.text}]"
            except Exception as e:
                bot_msg = f"[Connection Error: {e}]"
                logger.error(f"Connection failed: {e}")
                # Retry once after delay
                await asyncio.sleep(2)
                try:
                     # Simple retry for text only here for brevity in fix
                     if "[SEND_MOCK_IMAGE]" not in user_msg:
                        payload = {"user_message": user_msg, "session_id": session_id}
                        resp = await client.post(BASE_URL_CHAT, json=payload, timeout=300.0)
                        bot_msg = resp.json().get("response", "") if resp.status_code == 200 else f"[Retry Failed: {resp.text}]"
                except Exception as ex:
                     bot_msg = f"[Retry Failed: {ex}]"

            transcript.append(f"Bot: {bot_msg}")
            logger.info(f"[{case_id}] Bot: {bot_msg}")
            
            if "goodbye" in user_msg.lower() or ("gracias" in user_msg.lower() and "confirmad" in bot_msg.lower()):
                transcript.append("[Test Ended by User]")
                break
                
            # Slow down loop
            await asyncio.sleep(1)
            user_msg = simulator.generate_reply(bot_msg)
    
    with open(f"{LOGS_DIR}/transcript_{case_id}.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(transcript))
    
    logger.info(f"<-- Finished {case_id}")

async def main():
    if not os.path.exists(TEST_CASES_FILE):
        logger.error(f"Test cases file not found: {TEST_CASES_FILE}")
        return

    with open(TEST_CASES_FILE, "r", encoding="utf-8") as f:
        test_cases = json.load(f)
    
    for tc in test_cases:
        await run_test_case(tc)
        await asyncio.sleep(1) # Brief pause

if __name__ == "__main__":
    asyncio.run(main())
