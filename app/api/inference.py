from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
import requests
from typing import Optional, List, Dict, Any
import os

router = APIRouter(prefix="/deployments", tags=["inference"])


class GenerationParameters(BaseModel):
    adapter_id: Optional[str] = None
    adapter_source: Optional[str] = None
    api_token: Optional[str] = None

    best_of: int = 1
    decoder_input_details: bool = False
    details: bool = True
    do_sample: bool = True
    max_new_tokens: int = 20
    repetition_penalty: float = 1.0
    return_full_text: bool = False
    seed: Optional[int] = None
    stop: List[str] = []
    temperature: float = 0.7
    top_k: int = 50
    top_p: float = 0.9
    truncate: Optional[int] = None
    typical_p: float = 0.95
    watermark: bool = False


class InferenceRequest(BaseModel):
    inputs: str
    parameters: GenerationParameters = Field(default_factory=GenerationParameters)


@router.post("/{name}/infer")
async def generate_inference(
    name: str,
    request: InferenceRequest,
    namespace: str
):
    service_name = f"{name}-svc"

    base_url = os.getenv("LORAX_BASE_URL")

    
    if base_url:
        inference_url = base_url.rstrip("/") + "/generate"
    else:
        inference_url = f"http://localhost:9000/generate"
    
    print("INFERENCE URL:", inference_url)


    payload = {
        "inputs": request.inputs,
        "parameters": request.parameters.dict(exclude_none=True)
    }

    try:
        response = requests.post(inference_url, json=payload, timeout=120)
    except Exception as e:
        raise HTTPException(502, f"Failed to contact Lorax service: {e}")

    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"Inference failed: {response.text}"
        )

    # Return Lorax response EXACTLY as-is
    return response.json()
