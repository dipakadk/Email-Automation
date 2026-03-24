import httpx
from src.core.config.settings import get_settings
import logging
logger = logging.getLogger(__name__)
settings = get_settings()


class ZohoClient:
    BASE_AUTH_URL = "https://accounts.zoho.com/oauth/v2/token"
    BASE_API_URL = "https://mail.zoho.com/api/accounts"

    def __init__(self):
        self.refresh_token = settings.ZOHO_REFRESH_TOKEN
        self.client_id = settings.ZOHO_CLIENT_ID
        self.client_secret = settings.ZOHO_CLIENT_SECRET

    async def get_access_token(self) -> str:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.BASE_AUTH_URL,
                params={
                    "refresh_token": self.refresh_token,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                }
            )

            data = response.json()
            return data["access_token"]

    async def get_account_id(self) -> str:
        access_token = await self.get_access_token()

        async with httpx.AsyncClient() as client:
            response = await client.get(
                self.BASE_API_URL,
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"}
            )

            data = response.json()
            return data["data"][0]["accountId"]
        
    async def get_attachments_as_bytes(
    account_id: str,
    folder_id: str,
    message_id: str,
    access_token: str
    ) -> list[dict]:
        results = []

        async with httpx.AsyncClient() as client:

            info_response = await client.get(
                f"https://mail.zoho.com/api/accounts/{account_id}"
                f"/folders/{folder_id}/messages/{message_id}/attachmentinfo"
                f"?includeInline=false",
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"}
            )
            attachments = info_response.json().get("data", {}).get("attachments", [])
            logger.info(f"Found {len(attachments)} attachment(s)")

            for attachment in attachments:
                attachment_id   = attachment["attachmentId"]
                attachment_name = attachment["attachmentName"]
                content_type    = attachment.get("contentType", "application/octet-stream")
                size            = attachment.get("attachmentSize", 0)

                file_response = await client.get(
                    f"https://mail.zoho.com/api/accounts/{account_id}"
                    f"/folders/{folder_id}/messages/{message_id}"
                    f"/attachments/{attachment_id}",
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"}
                )

                file_bytes = file_response.content
                logger.info(f" '{attachment_name}' → {len(file_bytes)} bytes in memory")

                results.append({
                    "name":         attachment_name,
                    "content_type": content_type,
                    "size":         size,
                    "bytes":        file_bytes,
                })

        return results
