from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services.k8s_deployer import create_model_deployment

router = APIRouter(prefix="/deployments", tags=["deployments"])

class CreateDeploymentRequest(BaseModel):
    name: str
    namespace: str
    model_id: str
    hf_secret_name: str
    hf_secret_key: str
    cpu: str
    memory: str
    gpu: str
    replicas: int | None = 1

@router.post("/")
def create_deployment(req: CreateDeploymentRequest):
    try:
        result = create_model_deployment(req.model_dump())
        return {
            "deploymentId": result["deploymentId"],
            "status": "READY"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
