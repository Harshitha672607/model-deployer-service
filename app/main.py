from fastapi import FastAPI
import uvicorn
from app.api import deployments
from app.api.deployments import router as deployments_router
from app.api.inference import router as inference_router

app = FastAPI(title="Model Deployer Service")

app.include_router(deployments_router)
app.include_router(inference_router)


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)



