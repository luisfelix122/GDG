import asyncio
from typing import Dict, List
import logging
import sys
import datetime
import os
import httpx
from fastapi import FastAPI, HTTPException, Request, Response, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google.adk.runners import Runner
from google.adk.sessions.in_memory_session_service import InMemorySessionService
from google.genai import types
from agents.root_agent import root_agent
from agents.hair_agent import hair_agent
from agents.aesthetic_agent import aesthetic_agent
from agents.promo_agent import promo_agent
from tools.db_tools import execute_query
from services.logger_service import log_conversation

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("GoogleSpaAgent")

app = FastAPI(title="GoogleSpaAgent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    user_message: str
    session_id: str

# Shared session service to persist state across agents
session_service = InMemorySessionService()

# Unify app_name to allow agents to share the same session/history
APP_NAME = "GoogleSpaAgent"

# Runners for each agent
runners = {
    "root_agent": Runner(agent=root_agent, app_name=APP_NAME, session_service=session_service),
    "hair_agent": Runner(agent=hair_agent, app_name=APP_NAME, session_service=session_service),
    "aesthetic_agent": Runner(agent=aesthetic_agent, app_name=APP_NAME, session_service=session_service),
    "promo_agent": Runner(agent=promo_agent, app_name=APP_NAME, session_service=session_service)
}

# In-memory session state for POC (replacing sophisticated memory)
# Format: session_id -> current_agent_name
session_state = {}

# --- Message Buffering Configuration ---
MESSAGE_BUFFER_SECONDS = 5
SESSION_TIMEOUT_MINUTES = 30
MAX_RETRIES = 5
RETRY_DELAY_SECONDS = 1
message_buffers: Dict[str, List[str]] = {}
active_timers: Dict[str, asyncio.Task] = {}

async def run_agent(agent_name: str, session_id: str, user_msg: str) -> tuple[str, str | None]:
    """
    Runs the specified agent. 
    Returns: (accumulated_text_response, next_agent_name_if_transfer_detected)
    """
    runner = runners.get(agent_name)
    if not runner:
        raise ValueError(f"Agent {agent_name} not found")

    # Ensure session exists
    USER_ID = "default_user"
    
    session = await session_service.get_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=session_id
    )
    
    if not session:
        await session_service.create_session(
            app_name=APP_NAME, 
            user_id=USER_ID, 
            session_id=session_id
        )

    # Construct the message
    new_message = types.Content(
        role="user",
        parts=[types.Part(text=user_msg)]
    )
    
    response_text = ""
    transfer_to = None
    
    # Run the agent asynchronously
    async for event in runner.run_async(
        user_id=USER_ID, 
        session_id=session_id, 
        new_message=new_message
    ):
        # 1. Capture text content
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    response_text += part.text
                    
        # 2. Inspect Function Responses for Transfer Signals
        # In ADK, the agent tool execution returns a FunctionResponse event.
        # We check if any tool returned a transfer signal.
        if event.get_function_responses():
            for response in event.get_function_responses():
                # The response object structure depends on the ADK version, 
                # but typically has a 'response' which is a dict or string.
                # Since we return a string "TRANSFER: ..." in our tool impl, let's look for it.
                # Assuming simple string matching on the payload for this POC:
                # We interpret the tool outputs.
                
                # Note: 'response' might be a dictionary like {'result': 'TRANSFER: HAIR_AGENT'}
                # We cast to string to be safe and search.
                resp_str = str(response) 
                
                if "TRANSFER: HAIR_AGENT" in resp_str:
                    transfer_to = "hair_agent"
                elif "TRANSFER: AESTHETIC_AGENT" in resp_str:
                    transfer_to = "aesthetic_agent"
                elif "TRANSFER: PROMO_AGENT" in resp_str:
                    transfer_to = "promo_agent"
                elif "TRANSFER: ROOT_AGENT" in resp_str:
                    transfer_to = "root_agent"
                    
    return response_text, transfer_to

async def process_user_message(session_id: str, user_text: str) -> str:
    """
    Orchestrates the agent execution logic.
    Handles session state, time injection, and recursive handoffs.
    """
    # 1. Determine current agent
    # Normalize session state to Dict structure
    if session_id not in session_state:
        session_state[session_id] = {
            "current_agent": "root_agent",
            "last_active": datetime.datetime.now()
        }
    
    # Ensure it's a dict (migration safety for running process)
    if not isinstance(session_state[session_id], dict):
         session_state[session_id] = {
            "current_agent": session_state[session_id],
            "last_active": datetime.datetime.now()
        }

    # CHECK TIMEOUT
    last_active = session_state[session_id].get("last_active")
    if last_active:
        time_diff = datetime.datetime.now() - last_active
        if time_diff.total_seconds() > (SESSION_TIMEOUT_MINUTES * 60):
            logger.info(f"Session {session_id} timed out (Inactive for {time_diff}). Resetting to root_agent.")
            session_state[session_id]["current_agent"] = "root_agent"
            # Optional: Add context for the agent
            user_text = "[System: User returned after long absence. Welcome them back.] " + user_text

    # Update timestamp
    session_state[session_id]["last_active"] = datetime.datetime.now()
        
    current_agent_name = session_state[session_id].get("current_agent", "root_agent")
    
    final_response_text = ""
    MAX_HANDOFFS = 3
    handoff_count = 0
    loop_agent_name = current_agent_name
    
    # SYSTEM TIME INJECTION
    peru_tz = datetime.timezone(datetime.timedelta(hours=-5))
    now_peru = datetime.datetime.now(peru_tz)
    time_str = now_peru.strftime("%Y-%m-%d %H:%M")
    weekday_str = now_peru.strftime("%A") 

    dias = {
        "Monday": "Lunes", "Tuesday": "Martes", "Wednesday": "Miércoles",
        "Thursday": "Jueves", "Friday": "Viernes", "Saturday": "Sábado", "Sunday": "Domingo"
    }
    dia_str = dias.get(weekday_str, weekday_str)

    system_context = f"\n[SYSTEM: Current Date/Time (Peru): {time_str} ({dia_str}). User Phone: {session_id}. Interact based on this time. Use this phone number for bookings unless the user specifies otherwise.]"
    loop_user_msg = user_text + system_context
    
    # LOG: Incoming message
    # Detect if this is a System Event pretending to be a user message (e.g. from webhook injection)
    log_role = "user"
    log_type = "text"
    if user_text.strip().startswith("[SYSTEM"):
        log_role = "system"
        log_type = "system_event"
        
    await log_conversation(session_id, log_role, user_text, agent_name=current_agent_name, message_type=log_type)

    for attempt in range(MAX_RETRIES):
        try:
            while handoff_count < MAX_HANDOFFS:
                # Execute current agent
                response_text, transfer_target = await run_agent(loop_agent_name, session_id, loop_user_msg)
                
                if transfer_target:
                    logger.info(f"Transferring from {loop_agent_name} to {transfer_target}")
                    
                    # Update session state persistence
                    # Store as simple string in session_state for this key
                    if isinstance(session_state[session_id], dict):
                         session_state[session_id]["current_agent"] = transfer_target
                         session_state[session_id]["last_active"] = datetime.datetime.now()
                    else:
                         session_state[session_id] = {
                             "current_agent": transfer_target,
                             "last_active": datetime.datetime.now()
                         }

                    loop_agent_name = transfer_target
                    handoff_count += 1
                    continue 
                else:
                    final_response_text = response_text
                    break
            
            # If successful break retry loop
            break
            
        except Exception as e:
            logger.warning(f"Attempt {attempt+1}/{MAX_RETRIES} failed for session {session_id}: {e}")
            if attempt < MAX_RETRIES - 1:
                await asyncio.sleep(RETRY_DELAY_SECONDS)
                continue
            else:
                logger.error(f"All {MAX_RETRIES} attempts failed for session {session_id}")
                return "Lo siento, estoy teniendo dificultades técnicas momentáneas. Por favor intenta de nuevo en unos minutos."
    
    # LOG: Outgoing Bot Response
    final_agent = session_state[session_id].get("current_agent", "root_agent")
    await log_conversation(session_id, "assistant", final_response_text, agent_name=final_agent)

    return final_response_text

async def handle_buffered_message(phone_number: str):
    """
    Background task to process buffered messages after a delay.
    """
    try:
        await asyncio.sleep(MESSAGE_BUFFER_SECONDS)
        
        # Pop all messages
        msgs = message_buffers.pop(phone_number, [])
        if not msgs:
            return

        combined_text = " ".join(msgs)
        logger.info(f"Processing buffered message for {phone_number}: {combined_text}")
        
        # Use phone_number as session_id for WhatsApp users
        response_text = await process_user_message(session_id=phone_number, user_text=combined_text)
        
        # Send response via WhatsApp
        await send_whatsapp_message(phone_number, response_text)

    except asyncio.CancelledError:
        logger.info(f"Timer cancelled for {phone_number}")
        raise
    except Exception as e:
        logger.error(f"Error in buffered handler: {e}")
    finally:
        # Cleanup timer reference
        active_timers.pop(phone_number, None)

@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    Endpoint to interact with GoogleSpaAgent (Web/Test).
    Bypasses buffering for immediate feedback.
    """
    user_msg = request.user_message
    sess_id = request.session_id
    
    response_text = await process_user_message(sess_id, user_msg)
    
    return {"response": response_text, "current_agent": session_state.get(sess_id, {}).get("current_agent", "root_agent")}

# --- WhatsApp Webhook Integration ---

WEBHOOK_VERIFY_TOKEN = os.getenv("WEBHOOK_VERIFY_TOKEN", "my_secret_token")
WHATSAPP_API_TOKEN = os.getenv("WHATSAPP_API_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")

@app.get("/webhook")
async def verify_webhook(request: Request):
    """
    Verification endpoint for WhatsApp Webhook.
    """
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    if mode and token:
        if mode == "subscribe" and token == WEBHOOK_VERIFY_TOKEN:
            logger.info("WhatsApp Webhook verified!")
            return Response(content=challenge, media_type="text/plain")
        else:
            raise HTTPException(status_code=403, detail="Verification token mismatch")
    
    raise HTTPException(status_code=400, detail="Missing parameters")

@app.post("/webhook")
async def webhook_handler(request: Request):
    """
    Handles incoming WhatsApp messages with debouncing/buffering.
    """
    try:
        body = await request.json()
        logger.info(f"Incoming Webhook: {body}")

        # Check for status updates or other non-message events
        entry = body.get("entry", [])
        if not entry:
            return Response(content="OK", status_code=200)

        changes = entry[0].get("changes", [])
        if not changes:
            return Response(content="OK", status_code=200)
            
        value = changes[0].get("value", {})
        messages = value.get("messages", [])

        if not messages:
            return Response(content="OK", status_code=200)

        # Process the first message
        message = messages[0]
        from_number = message.get("from") # Customer's phone number
        msg_body = ""
        
        if message.get("type") == "text":
            msg_body = message.get("text", {}).get("body", "")
            
            # Text messages are also subject to buffering but they are fast enough to just schedule
            if from_number and msg_body:
                logger.info(f"Received message from {from_number}: {msg_body}")
                
                # --- BUFFERING LOGIC ---
                # 1. Add to buffer
                if from_number not in message_buffers:
                    message_buffers[from_number] = []
                message_buffers[from_number].append(msg_body)
                
                # 2. Reset Timer
                if from_number in active_timers:
                    active_timers[from_number].cancel()
                
                # 3. Start new timer
                task = asyncio.create_task(handle_buffered_message(from_number))
                active_timers[from_number] = task

        elif message.get("type") == "image":
            image_id = message.get("image", {}).get("id")
            if from_number and image_id:
                logger.info(f"Received image from {from_number} (Media ID: {image_id}) - Scheduling background task")
                # Fire and forget background task
                asyncio.create_task(handle_image_message(from_number, image_id))

        elif message.get("type") == "audio":
            audio_id = message.get("audio", {}).get("id")
            if from_number and audio_id:
                logger.info(f"Received audio from {from_number} (Media ID: {audio_id}) - Scheduling background task")
                # Fire and forget background task
                asyncio.create_task(handle_audio_message(from_number, audio_id))

        # Always return OK immediately to prevent WhatsApp retries
        return Response(content="OK", status_code=200)

    except Exception as e:
        logger.error(f"Error handling webhook: {e}")
        return Response(content="OK", status_code=200)

async def handle_image_message(from_number: str, image_id: str):
    """
    Background task to handle image processing.
    """
    for attempt in range(MAX_RETRIES):
        try:
            from utils.whatsapp_media import download_media
            from services.payment_validator import validate_yape_image
            
            # LOG: Image received
            actual_agent = session_state.get(from_number, {}).get("current_agent", "root_agent")
            await log_conversation(from_number, "user", "[IMAGE RECEIVED]", agent_name=actual_agent, message_type="image")

            image_bytes = await download_media(image_id)
            result = await validate_yape_image(image_bytes)
            
            # Inject System Event
            system_msg = f"[SYSTEM EVENT: User uploaded an image. Validation Result: {result['status']}. Details: {result['message_for_agent']} Detectado: {result.get('amount_detected', 0)}]"
            
            # LOG: System Event
            await log_conversation(from_number, "system", system_msg, agent_name="payment_validator", message_type="system_event")
            
            # Process via agent (Agent will respond)
            response_text = await process_user_message(session_id=from_number, user_text=system_msg)
            await send_whatsapp_message(from_number, response_text)
            
            # Success
            break
            
        except Exception as ex:
            logger.warning(f"Image processing attempt {attempt+1}/{MAX_RETRIES} failed: {ex}")
            if attempt < MAX_RETRIES - 1:
                await asyncio.sleep(RETRY_DELAY_SECONDS)
            else:
                logger.error(f"All image processing attempts failed for {from_number}")
                await send_whatsapp_message(from_number, "Lo siento, no pude procesar la imagen tras varios intentos. Por favor verifica tu conexión o espera unos minutos e intenta de nuevo.")

async def handle_audio_message(from_number: str, audio_id: str):
    """
    Background task to handle audio processing.
    """
    for attempt in range(MAX_RETRIES):
        try:
            from utils.whatsapp_media import download_media
            from services.transcriber import transcribe_audio
            
            # LOG: Audio received
            actual_agent = session_state.get(from_number, {}).get("current_agent", "root_agent")
            await log_conversation(from_number, "user", "[AUDIO RECEIVED]", agent_name=actual_agent, message_type="audio")

            audio_bytes = await download_media(audio_id)
            transcription = await transcribe_audio(audio_bytes)
            
            # LOG: Transcription result
            system_msg = f"[SYSTEM EVENT: Audio Transcribed. Text: '{transcription}']"
            await log_conversation(from_number, "system", system_msg, agent_name="transcriber", message_type="system_event")

            if transcription == "[NO_SPEECH]":
                    await send_whatsapp_message(from_number, "Lo siento, no pude escuchar tu audio. ¿Podrías escribirlo?")
            else:
                # Process via agent as if user typed it
                response_text = await process_user_message(session_id=from_number, user_text=transcription)
                await send_whatsapp_message(from_number, response_text)
            
            # Success
            break
                
        except Exception as ex:
            logger.warning(f"Audio processing attempt {attempt+1}/{MAX_RETRIES} failed: {ex}")
            if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY_SECONDS)
            else:
                    logger.error(f"All audio processing attempts failed for {from_number}")
                    await send_whatsapp_message(from_number, "Lo siento, no pude procesar tu nota de voz tras varios intentos. Por favor intenta escribirlo.")

# ... (existing functions) ...

# --- Debug API ---

@app.post("/debug/simulate-payment", tags=["debug"])
async def debug_simulate_payment(file: UploadFile, phone_number: str = Form(...)):
    """
    Debug endpoint to simulate a Yape payment by uploading an image directly.
    """
    from services.payment_validator import validate_yape_image
    
    # Step A: Read
    image_bytes = await file.read()
    
    # Step B: Validate
    result = await validate_yape_image(image_bytes)
    
    # Step C: Inject
    system_text = f"[SYSTEM EVENT: User uploaded an image. Validation Result: {result['status']}. Details: {result['message_for_agent']} Detectado: {result.get('amount_detected', 0)}]"
    
    # LOG: System Event
    await log_conversation(phone_number, "system", system_text, agent_name="payment_validator", message_type="system_event")

    # Step D: Agent Interaction
    agent_response = await process_user_message(phone_number, system_text)
    
    return {
        "vision_analysis": result,
        "agent_reply": agent_response
    }

async def send_whatsapp_message(to: str, text: str):
    """
    Sends a text message via WhatsApp Graph API using httpx.
    """
    if not WHATSAPP_API_TOKEN or not PHONE_NUMBER_ID:
        logger.error("WhatsApp credentials not set. Cannot send message.")
        return

    url = f"https://graph.facebook.com/v17.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_API_TOKEN}",
        "Content-Type": "application/json"
    }
    data = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text}
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(url, headers=headers, json=data)
            response.raise_for_status()
            logger.info(f"Message sent to {to}")
        except httpx.HTTPStatusError as e:
            logger.error(f"Failed to send message: {e.response.text}")
        except Exception as e:
            logger.error(f"Error sending WhatsApp message: {e}")


@app.get("/")
def health_check():
    return {"status": "ok", "system": "GoogleSpaAgent v1.0"}

# --- Dashboard API ---

class AppointmentSchema(BaseModel):
    id: int
    sede: str
    servicio: str
    cliente_telefono: str
    cliente_nombre: str
    fecha: datetime.date
    hora: datetime.time
    estado: str

@app.get("/api/appointments", response_model=List[AppointmentSchema])
async def get_appointments(
    date: str | None = None, 
    start: str | None = None, 
    end: str | None = None
):
    """
    Retrieves appointments with optional filtering.
    - filter by exact date: /api/appointments?date=2023-10-27
    - filter by range: /api/appointments?start=2023-10-27T00:00:00&end=2023-10-28T23:59:59
    Ordered by date descending.
    """
    base_query = """
        SELECT 
            c.id, 
            s.nombre as sede, 
            ser.nombre as servicio, 
            c.cliente_telefono, 
            c.cliente_nombre, 
            c.fecha, 
            c.hora, 
            c.estado 
        FROM citas c
        JOIN sedes s ON c.sede_id = s.id
        JOIN servicios ser ON c.servicio_id = ser.id
        WHERE 1=1
    """
    params = []

    if date:
        base_query += " AND c.fecha = %s"
        params.append(date)
    
    # Filter by range (combining date and time)
    # Postgres allows adding date + time to get timestamp
    if start:
        base_query += " AND (c.fecha + c.hora) >= %s"
        params.append(start)
        
    if end:
        base_query += " AND (c.fecha + c.hora) <= %s"
        params.append(end)

    base_query += " ORDER BY c.fecha DESC, c.hora DESC"
    
    results = execute_query(base_query, tuple(params))
    return results
