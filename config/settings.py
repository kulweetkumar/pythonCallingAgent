from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # LiveKit
    LIVEKIT_URL: str
    LIVEKIT_API_KEY: str
    LIVEKIT_API_SECRET: str

    # SIP
    SIP_TRUNK_ADDRESS: str
    SIP_AUTH_USERNAME: str
    SIP_AUTH_PASSWORD: str
    SIP_FROM_NUMBER: str

    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings():
    return Settings()
