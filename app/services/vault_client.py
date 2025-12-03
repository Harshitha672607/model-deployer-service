import os
import base64
import hvac


class VaultKubeConfigError(Exception):
    pass


def get_vault_client() -> hvac.Client:
    vault_addr = os.environ.get("VAULT_ADDR")
    vault_token = os.environ.get("VAULT_TOKEN")

    if not vault_addr or not vault_token:
        raise VaultKubeConfigError(
            "VAULT_ADDR or VAULT_TOKEN not set in environment."
        )

    client = hvac.Client(url=vault_addr, token=vault_token)

    if not client.is_authenticated():
        raise VaultKubeConfigError("Failed to authenticate with Vault.")

    return client


def load_kubeconfig_from_vault() -> str:
    secret_path = os.environ.get("VAULT_KUBECONFIG_PATH", "k8s/config")
    secret_key = os.environ.get("VAULT_KUBECONFIG_KEY", "kubeconfig")

    client = get_vault_client()

    secret = client.secrets.kv.v2.read_secret_version(
        path=secret_path
    )

    data = secret["data"]["data"]
    if secret_key not in data:
        raise VaultKubeConfigError(
            f"Key '{secret_key}' not found in Vault secret at path '{secret_path}'."
        )

    value = data[secret_key]
    try:
        decoded = base64.b64decode(value).decode("utf-8")
        if "apiVersion" in decoded:
            return decoded
    except Exception:
        pass
    return value
