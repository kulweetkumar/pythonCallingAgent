from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers.api import router as api_router


app = FastAPI(
    title="FastAPI SIP & User Service",
    description="API for handling SIP calls and user management",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
@app.get("/")
def root():
    return {"message": "Welcome to FastAPI SIP & User Service"}
