import os
import httpx
import logging

logger = logging.getLogger("GoogleSpaAgent.media")

async def download_media(media_id: str) -> bytes:
    """
    Downloads media content from WhatsApp Cloud API given a media_id.
    """
    api_token = os.getenv("WHATSAPP_API_TOKEN")
    if not api_token:
        logger.error("WHATSAPP_API_TOKEN not set")
        raise ValueError("WHATSAPP_API_TOKEN not set")

    headers = {
        "Authorization": f"Bearer {api_token}"
    }
    
    async with httpx.AsyncClient() as client:
        # 1. Get Media URL
        url_query = f"https://graph.facebook.com/v18.0/{media_id}"
        logger.info(f"Fetching media URL from: {url_query}")
        
        resp_url = await client.get(url_query, headers=headers)
        if resp_url.status_code != 200:
            logger.error(f"Failed to get media URL: {resp_url.text}")
            raise Exception(f"Failed to get media URL: {resp_url.status_code}")
            
        media_info = resp_url.json()
        media_url = media_info.get("url")
        if not media_url:
             raise Exception("Media URL not found in response")

        # 2. Download Media Binary
        logger.info(f"Downloading binary from: {media_url}")
        resp_binary = await client.get(media_url, headers=headers)
        if resp_binary.status_code != 200:
            logger.error(f"Failed to download binary: {resp_binary.status_code}")
            raise Exception(f"Failed to download binary: {resp_binary.status_code}")
            
        return resp_binary.content
