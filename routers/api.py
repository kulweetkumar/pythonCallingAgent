from fastapi import APIRouter, Response, BackgroundTasks
from controllers.call_controller import CallController
from models.sip_models import SIPCallRequest

router = APIRouter(prefix="/call",tags=["Call"])

call_controller = CallController()

@router.post("/sip/ai")
async def create_sip_call_ai(req: SIPCallRequest,res: Response,background_tasks: BackgroundTasks):
    return await call_controller.create_outbound_call(req, res, background_tasks)
