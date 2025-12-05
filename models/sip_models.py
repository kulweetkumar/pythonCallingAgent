from pydantic import BaseModel, Field

class SIPCallRequest(BaseModel):
    room_name: str = Field(..., description="LiveKit room name")
    phone_number: str = Field(..., description="Phone number to call (must start with +)")
    participant_identity: str = Field(..., description="Unique identifier for the participant")

    class Config:
        schema_extra = {
            "example": {
                "room_name": "test-room-001",
                "phone_number": "+1234567890",
                "participant_identity": "caller-001"
            }
        }
