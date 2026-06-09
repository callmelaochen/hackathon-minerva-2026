import json
import os

from azure.core.credentials import AzureSasCredential
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv

load_dotenv()

_account_url = os.environ["AZURE_STORAGE_ACCOUNT_URL"]
_container_name = os.environ["AZURE_CONTAINER_NAME"]
_sas_token = os.environ["AZURE_SAS_TOKEN"]

_client = BlobServiceClient(
    account_url=_account_url,
    credential=AzureSasCredential(_sas_token),
)
_container = _client.get_container_client(_container_name)


def list_blobs() -> list[str]:
    return [b.name for b in _container.list_blobs()]


def download_blob(name: str) -> dict:
    data = _container.download_blob(name).readall()
    return json.loads(data)
