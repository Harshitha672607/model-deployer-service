from fastapi import APIRouter
from app.data.k8s_deployer import (DeploymentCreateRequest,DeploymentCreateResponse,)
from app.services.k8s_deployer import K8sDeployer
from fastapi import HTTPException
from kubernetes.client import ApiException
router = APIRouter(prefix="/deployments", tags=["deployments"])
_deployer = K8sDeployer()


@router.post("", response_model=DeploymentCreateResponse)
def create_deployment(payload: DeploymentCreateRequest):
    return _deployer.create_deployment_and_service(payload)



@router.get("", response_model=list[DeploymentCreateResponse])
def list_deployments(namespace: str):
    try:
        deployments = _deployer.apps_api.list_namespaced_deployment(namespace=namespace)
        return [DeploymentCreateResponse(
            deploymentId=deployment.metadata.uid,
            serviceName=deployment.metadata.name,  
            namespace=namespace
        ) for deployment in deployments.items]
    except ApiException as e:
        raise HTTPException(status_code=500, detail=f"Error fetching deployments: {e}")


@router.get("/{deployment_name}", response_model=DeploymentCreateResponse)
def get_deployment(namespace: str, deployment_name: str):
    try:
        deployment = _deployer.apps_api.read_namespaced_deployment(name=deployment_name, namespace=namespace)
        return DeploymentCreateResponse(
            deploymentId=deployment.metadata.uid,
            serviceName=deployment.metadata.name,
            namespace=namespace
        )
    except ApiException as e:
        raise HTTPException(status_code=404, detail=f"Deployment {deployment_name} not found in namespace {namespace}")


@router.delete("/{deployment_name}", response_model=dict)
def delete_deployment(namespace: str, deployment_name: str):
    try:
        _deployer.apps_api.delete_namespaced_deployment(name=deployment_name, namespace=namespace)
        return {"message": f"Deployment {deployment_name} deleted successfully from namespace {namespace}"}
    except ApiException as e:
        raise HTTPException(status_code=404, detail=f"Deployment {deployment_name} not found in namespace {namespace}")
