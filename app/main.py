from fastapi import FastAPI
from app.api.deployments import router as deployments_router

app = FastAPI()

app.include_router(deployments_router)
