from fastapi import Response, BackgroundTasks
from services.sip_service import SIPService
from utils.response import success, error400, error500
from models.sip_models import SIPCallRequest
import asyncio
import logging
import os

logger = logging.getLogger(__name__)

class CallController:
    def __init__(self):
        self.sip_service = SIPService()

    async def create_outbound_call(self, request_data: SIPCallRequest, res: Response, background_tasks: BackgroundTasks):
        room_name = request_data.room_name
        phone_number = request_data.phone_number
        participant_identity = request_data.participant_identity
        if not room_name or not phone_number or not participant_identity:
            return error400(res, "room_name, phone_number, participant_identity are required")
        if not phone_number.startswith('+'):
            logger.error(f"Phone number must start with '+': {phone_number}")
            return error400(res, f"Invalid phone number format. Must start with '+': {phone_number}")

        try:
            result = await self.sip_service.make_sip_call(request_data)
            if not result.get("success"):
                return error500(res, result.get("error"))
            task = asyncio.create_task(self.ai_call_agent(room_name))
            self.sip_service.active_tasks.add(task)
            task.add_done_callback(lambda t: self.sip_service.active_tasks.discard(t))
            return success(res, "SIP call created with AI agent", {"call_result": result})
        except Exception as e:
            logger.error(f"Error creating outbound call: {e}", exc_info=True)
            return error500(res, str(e))

    async def ai_call_agent(self, room_name: str):
        try:
            await asyncio.sleep(3)
            
            greetings = ["Hey, hello!", "How are you?", "Hope you're having a good day!"]
            
            for idx, msg in enumerate(greetings, 1):
                logger.info(f"[AI AGENT] Processing greeting {idx}/{len(greetings)}: '{msg}'")
                
                audio_file = await asyncio.to_thread(
                    self.sip_service.text_to_audio_file, 
                    msg
                )
                
                logger.info(f"[AI AGENT] Audio file created: {audio_file}")
                
                try:
                    # Send audio to LiveKit
                    await self.sip_service.send_audio_to_livekit(room_name, audio_file)
                    logger.info(f"[AI AGENT] Successfully sent greeting {idx}")
                    
                    # Pause between messages
                    if idx < len(greetings):
                        logger.info(f"[AI AGENT] Pausing 2 seconds before next message...")
                        await asyncio.sleep(2)
                    
                finally:
                    # Clean up temp file
                    try:
                        if os.path.exists(audio_file):
                            os.unlink(audio_file)
                            logger.debug(f"[AI AGENT] Cleaned up audio file: {audio_file}")
                    except Exception as cleanup_error:
                        logger.warning(f"[AI AGENT] Failed to cleanup audio file: {cleanup_error}")
            
            logger.info(f"[AI AGENT] ✓ Completed all greetings for room: {room_name}")
            
        except Exception as e:
            logger.error(f"[AI AGENT] ✗ Error in ai_call_agent for room {room_name}: {e}", exc_info=True)


