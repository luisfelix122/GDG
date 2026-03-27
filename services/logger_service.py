import asyncio
import json
import logging
from tools.db_tools import execute_update

logger = logging.getLogger("GoogleSpaAgent.Logger")

async def log_conversation(session_id: str, role: str, content: str, agent_name: str = None, message_type: str = "text", metadata: dict = {}):
    """
    Logs a chat message to the 'historial_chat' table.
    This function acts as an asynchronous wrapper around the synchronous DB update.
    """
    try:
        # Convert metadata to JSON string
        meta_json = json.dumps(metadata) if metadata else '{}'
        
        query = """
            INSERT INTO historial_chat (id_sesion, rol, nombre_agente, tipo_mensaje, contenido, metadatos)
            VALUES (%s, %s, %s, %s, %s, %s)
        """
        params = (session_id, role, agent_name, message_type, content, meta_json)
        
        # Offload synchronous DB call to a separate thread to prevent blocking the event loop
        await asyncio.to_thread(execute_update, query, params)
        
    except Exception as e:
        logger.error(f"Failed to log conversation: {e}")
