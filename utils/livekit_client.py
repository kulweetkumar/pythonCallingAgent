import os
from dotenv import load_dotenv
from livekit import api

load_dotenv()

LIVEKIT_URL = os.getenv("LIVEKIT_URL")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET")

_livekit_client = None

def get_livekit_client():
    """
    Returns a singleton LiveKit API client.
    In newer versions, use livekit.api.LiveKitAPI
    """
    global _livekit_client
    if _livekit_client is None:
        _livekit_client = api.LiveKitAPI(
            url=LIVEKIT_URL,
            api_key=LIVEKIT_API_KEY,
            api_secret=LIVEKIT_API_SECRET
        )
    return _livekit_client

def close_livekit_client():
    """
    Close LiveKit client if needed.
    """
    global _livekit_client
    if _livekit_client is not None:
        # Cleanup if necessary
        _livekit_client = None