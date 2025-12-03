import os
import yaml
import base64
import tempfile
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from kubernetes import client, config
import hvac  # Vault client

# -------------------------------------------------------
# Template setup
# -------------------------------------------------------
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=False,
)

_k8s_initialized = False  # ensures K8s client loads only once


# -------------------------------------------------------
# Template rendering
# -------------------------------------------------------
def render_template(template_name: str, context: dict) -> str:
    template = env.get_template(template_name)
    return template.render(**context)


# -------------------------------------------------------
# PROD MODE: Load kubeconfig from Vault
# -------------------------------------------------------
def load_kubeconfig_from_vault():
    print("🔐 [PROD MODE] Loading kubeconfig from Vault...")

    vault_addr = os.getenv("VAULT_ADDRESS")
    vault_token = os.getenv("VAULT_TOKEN")
    secret_path = os.getenv("VAULT_KUBECONFIG_PATH")
    secret_key = os.getenv("VAULT_KUBECONFIG_KEY", "kubeconfig")

    if not all([vault_addr, vault_token, secret_path]):
        raise RuntimeError("Vault environment variables are missing.")

    client_vault = hvac.Client(url=vault_addr, token=vault_token)

    if not client_vault.is_authenticated():
        raise RuntimeError("Vault authentication failed!")

    secret = client_vault.secrets.kv.v2.read_secret_version(path=secret_path)
    kubeconfig_value = secret["data"]["data"][secret_key]

    # Decode base64 if needed
    try:
        kubeconfig_str = base64.b64decode(kubeconfig_value).decode("utf-8")
    except Exception:
        kubeconfig_str = kubeconfig_value  # raw YAML

    # Write kubeconfig to a temp file
    tmp = tempfile.NamedTemporaryFile(delete=False)
    tmp.write(kubeconfig_str.encode())
    tmp.flush()

    print("🔐 [PROD MODE] Kubeconfig successfully loaded from Vault.")
    config.load_kube_config(config_file=tmp.name)


# -------------------------------------------------------
# DEV MODE: Load local kubeconfig + use kubectl proxy
# -------------------------------------------------------
def load_kubeconfig_dev():
    print("🧪 [DEV MODE] Loading local kubeconfig + kubectl proxy")

    kubeconfig_path = str(Path.home() / ".kube" / "config")

    if not Path(kubeconfig_path).exists():
        raise RuntimeError(f"Local kubeconfig not found at {kubeconfig_path}")

    config.load_kube_config(config_file=kubeconfig_path)

    # Force the API endpoint to use kubectl proxy
    proxy_url = "http://127.0.0.1:8001"
    print(f"🧪 [DEV MODE] Forcing Kubernetes client to use proxy at {proxy_url}")

    cfg = client.Configuration()
    cfg.host = proxy_url
    cfg.verify_ssl = False

    client.Configuration.set_default(cfg)

    print("🧪 [DEV MODE] Kubernetes client configured via kubectl proxy.")


# -------------------------------------------------------
# INIT K8S CLIENT (AUTO SWITCH DEV/PROD)
# -------------------------------------------------------
def init_k8s_client():
    global _k8s_initialized
    if _k8s_initialized:
        return

    mode = os.getenv("DEPLOYER_MODE", "dev").lower()
    print(f"🚀 Initializing Kubernetes client in mode: {mode}")

    if mode == "prod":
        load_kubeconfig_from_vault()
    else:
        load_kubeconfig_dev()

    _k8s_initialized = True
    print("🚀 Kubernetes client initialized.")


# -------------------------------------------------------
# CREATE DEPLOYMENT
# -------------------------------------------------------
def create_k8s_deployment(yaml_str: str, namespace: str):
    k8s_apps = client.AppsV1Api()
    deployment = yaml.safe_load(yaml_str)
    return k8s_apps.create_namespaced_deployment(namespace=namespace, body=deployment)


# -------------------------------------------------------
# CREATE SERVICE
# -------------------------------------------------------
def create_k8s_service(yaml_str: str, namespace: str):
    k8s_core = client.CoreV1Api()
    service = yaml.safe_load(yaml_str)
    return k8s_core.create_namespaced_service(namespace=namespace, body=service)


# -------------------------------------------------------
# MAIN ENTRY: CALLED FROM FASTAPI
# -------------------------------------------------------
def create_model_deployment(payload: dict) -> dict:
    # Initialize Kubernetes client
    init_k8s_client()

    # Render Deployment + Service YAML
    deployment_yaml = render_template("deployment.j2", payload)
    service_yaml = render_template("service.j2", payload)

    print("📦 Rendering Deployment & Service YAML complete.")

    # Apply Deployment
    dep_resp = create_k8s_deployment(deployment_yaml, payload["namespace"])
    svc_resp = create_k8s_service(service_yaml, payload["namespace"])

    print("📦 Deployment and Service created successfully.")

    return {
        "deploymentId": dep_resp.metadata.uid,
        "deploymentName": dep_resp.metadata.name,
        "serviceName": svc_resp.metadata.name,
        "namespace": payload["namespace"],
        "status": "READY",
    }
