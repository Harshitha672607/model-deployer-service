
from pydantic import BaseModel, Field
from typing import Optional


class DeploymentCreateRequest(BaseModel):
    name: str = Field(..., example="lorax")
    namespace: str = Field(..., example="lorax")
    model_id: str = Field(..., example="yahma/llama-7b-hf")
    image: str = Field(
    "ghcr.io/huggingface/lorax:0.4.0",
    example="ghcr.io/huggingface/lorax:0.4.0"
)
    
    container_port: int = 39200
    cpu_request: str = "4"
    memory_request: str = "24Gi"
    gpu_request: str = "1"

    cpu_limit: str = "4"
    memory_limit: str = "32Gi"
    gpu_limit: str = "1"


class DeploymentCreateResponse(BaseModel):
    deploymentId: str
    serviceName: str
    namespace: str
