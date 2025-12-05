# utils/call_logger.py
import logging
from datetime import datetime
import json
import os

logger = logging.getLogger("call_logger")
logger.setLevel(logging.INFO)

# Optional: log to file
log_file = os.getenv("CALL_LOG_FILE", "call_events.log")
file_handler = logging.FileHandler(log_file)
formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

def log_call_event(event_type: str, room_name: str, phone_number: str = None,
                   duration_seconds: float = None, conversation: list = None,
                   error: str = None, reason: str = None):
    """
    Log SIP call events with optional details.
    
    Args:
        event_type (str): Event type, e.g., CALL_ACCEPTED, CALL_ENDED, CALL_FAILED.
        room_name (str): Name of the room or call session.
        phone_number (str, optional): Phone number associated with the call.
        duration_seconds (float, optional): Call duration if ended.
        conversation (list, optional): List of conversation messages.
        error (str, optional): Error message if failed.
        reason (str, optional): Reason for declined or failed call.
    """
    log_data = {
        "timestamp": datetime.utcnow().isoformat(),
        "event_type": event_type,
        "room_name": room_name,
        "phone_number": phone_number,
        "duration_seconds": duration_seconds,
        "conversation": conversation,
        "error": error,
        "reason": reason
    }
    
    # Remove keys with None values
    log_data = {k: v for k, v in log_data.items() if v is not None}
    
    # Log as JSON for structured logging
    logger.info(json.dumps(log_data))
