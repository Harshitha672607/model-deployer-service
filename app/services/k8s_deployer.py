import os
import yaml
import logging
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from kubernetes import client, config
from kubernetes.client import ApiException
from app.data.k8s_deployer import DeploymentCreateRequest, DeploymentCreateResponse
from app.services.vault_client import get_hf_token_b64

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class K8sDeployer:
    def __init__(self) -> None:
        kubeconfig = os.getenv("KUBECONFIG")
        if kubeconfig and Path(kubeconfig).exists():
            logger.info(f"Using kubeconfig from: {kubeconfig}")
            config.load_kube_config(config_file=kubeconfig)
        else:
            try:
                logger.info("Loading kubeconfig from in-cluster configuration...")
                config.load_incluster_config()
            except Exception as e:
                logger.error(f"Error loading in-cluster config: {e}. Falling back to default kubeconfig.")
                config.load_kube_config()

        templates_dir = Path(__file__).resolve().parents[1] / "templates"
        self.jinja_env = Environment(loader=FileSystemLoader(str(templates_dir)))
        logger.info(f"Jinja loading templates from: {templates_dir}")

        self.apps_api = client.AppsV1Api()
        self.core_api = client.CoreV1Api()

    def create_deployment_and_service(self, req: DeploymentCreateRequest) -> DeploymentCreateResponse:
        self._ensure_hf_secret(namespace=req.namespace)
        deployment_uid = self._create_deployment(req)
        service_name = self._create_service(req)

        return DeploymentCreateResponse(
            deploymentId=deployment_uid,
            serviceName=service_name,
            namespace=req.namespace,
        )

    def _ensure_hf_secret(self, namespace: str) -> None:
        token_b64 = get_hf_token_b64()

        template = self.jinja_env.get_template("lorax_secret.yaml.j2")
        rendered = template.render(namespace=namespace, token_b64=token_b64)
        body = yaml.safe_load(rendered)

        try:
            self.core_api.create_namespaced_secret(namespace=namespace, body=body)
        except ApiException as e:
            if e.status == 409:
                logger.info(f"Secret already exists in namespace {namespace}. Skipping creation.")
            else:
                logger.error(f"Error creating secret in namespace {namespace}: {e}")
                raise

    def _create_deployment(self, req: DeploymentCreateRequest) -> str:
        template = self.jinja_env.get_template("deployment.yaml.j2")
        logger.info("Rendering deployment template with parameters...")
        rendered = template.render(
            name=req.name,
            namespace=req.namespace,
            model_id=req.model_id,
            image=req.image,
            container_port=req.container_port,
            cpu_request=req.cpu_request,
            memory_request=req.memory_request,
            gpu_request=req.gpu_request,
            cpu_limit=req.cpu_limit,
            memory_limit=req.memory_limit,
            gpu_limit=req.gpu_limit,
        )
        body = yaml.safe_load(rendered)

        try:
            deployment = self.apps_api.create_namespaced_deployment(namespace=req.namespace, body=body)
            return deployment.metadata.uid
        except ApiException as e:
            logger.error(f"Error creating deployment in namespace {req.namespace}: {e}")
            raise

    # def _create_service(self, req: DeploymentCreateRequest) -> str:
    #     service_name = f"{req.name}-svc"
    #     body = {
    #         "apiVersion": "v1",
    #         "kind": "Service",
    #         "metadata": {
    #             "name": service_name,
    #             "namespace": req.namespace,
    #         },
    #         "spec": {
    #             "selector": {"app": req.name},
    #             "ports": [
    #                 {
    #                     "name": "http",
    #                     "protocol": "TCP",
    #                     "port": 80,
    #                     "targetPort": req.container_port,
    #                 }
    #             ],
    #         },
    #     }

    #     try:
    #         svc = self.core_api.create_namespaced_service(namespace=req.namespace, body=body)
    #     except ApiException as e:
    #         if e.status == 409:
    #             logger.info(f"Service already exists in namespace {req.namespace}. Skipping creation.")
    #             svc = self.core_api.read_namespaced_service(name=service_name, namespace=req.namespace)
    #         else:
    #             logger.error(f"Error creating service in namespace {req.namespace}: {e}")
    #             raise

    #     return svc.metadata.name
    def _create_service(self, req: DeploymentCreateRequest) -> str:
        # Render the service template dynamically
        template = self.jinja_env.get_template("lorax_service.yaml.j2")
        logger.info("Rendering service template with parameters...")
        
        # Render the template with the required values (namespace, name, etc.)
        rendered = template.render(
            name=req.name,               # Deployment name (e.g., lorax)
            namespace=req.namespace      # Namespace (e.g., loraxx)
        )
        
        # Parse the rendered YAML string into a Python dict
        body = yaml.safe_load(rendered)
        
        try:
            # Create the service in Kubernetes
            svc = self.core_api.create_namespaced_service(namespace=req.namespace, body=body)
            logger.info(f"Service '{svc.metadata.name}' created successfully in namespace {req.namespace}")
        except ApiException as e:
            if e.status == 409:
                # If service already exists, read the existing service
                logger.info(f"Service '{req.name}-svc' already exists in namespace {req.namespace}. Skipping creation.")
                svc = self.core_api.read_namespaced_service(name=f"{req.name}-svc", namespace=req.namespace)
            else:
                # If any other error occurs, log it
                logger.error(f"Error creating service in namespace {req.namespace}: {e}")
                raise

        return svc.metadata.name  # Return the service name
