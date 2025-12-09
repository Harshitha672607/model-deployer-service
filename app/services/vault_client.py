import os
import base64
from functools import lru_cache
import hvac
from dotenv import load_dotenv

load_dotenv()

@lru_cache
def _vault_client() -> hvac.Client:
    addr = os.environ["VAULT_ADDR"]
    token = os.environ["VAULT_TOKEN"]
    client = hvac.Client(url=addr, token=token)
    if not client.is_authenticated():
        raise RuntimeError("Vault authentication failed")
    return client


def get_hf_token_b64() -> str:
    if os.getenv("DISABLE_VAULT", "false").lower() == "true":
        print(" Vault disabled - using dummy HF token")
        return base64.b64encode("dummy-token".encode()).decode()
    path = os.getenv("VAULT_HF_TOKEN_PATH", "secret/data/hf-token")
    key = os.getenv("VAULT_HF_TOKEN_KEY", "token")

    client = _vault_client()

    # KV v2 layout
    secret = client.secrets.kv.v2.read_secret_version(path=path)
    token = secret["data"]["data"][key]

    return base64.b64encode(token.encode("utf-8")).decode()
