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

    
    # Auth                                                                 
    async def get_access_token(self) -> str:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.BASE_AUTH_URL,
                params={
                    "refresh_token": self.refresh_token,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                },
            )
            data = response.json()
            return data["access_token"]

    async def get_account_id(self) -> str:
        access_token = await self.get_access_token()
        async with httpx.AsyncClient() as client:
            response = await client.get(
                self.BASE_API_URL,
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
            )
            data = response.json()
            return data["data"][0]["accountId"]

    
    # Fetch email body                                                     
    async def get_message_body(
        self,
        account_id: str,
        message_id: str,
        access_token: str,
    ) -> str:
        """Fetch the plain-text body of an email message from Zoho."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_API_URL}/{account_id}/messages/{message_id}/content",
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
            )
            data = response.json()
            content = data.get("data", {})
            body = content.get("content", "")
            logger.info("Fetched message body: %d chars", len(body))
            return body

    
    # Fetch attachments                                                    #
    async def get_attachments_as_bytes(
        self,
        account_id: str,
        folder_id: str,
        message_id: str,
        access_token: str,
    ) -> list[dict]:
        """Download all non-inline attachments for a message."""
        results = []

        async with httpx.AsyncClient() as client:
            info_response = await client.get(
                f"{self.BASE_API_URL}/{account_id}"
                f"/folders/{folder_id}/messages/{message_id}/attachmentinfo"
                f"?includeInline=false",
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
            )
            attachments = (
                info_response.json().get("data", {}).get("attachments", [])
            )
            logger.info("Found %d attachment(s)", len(attachments))

            for attachment in attachments:
                attachment_id = attachment["attachmentId"]
                attachment_name = attachment["attachmentName"]
                content_type = attachment.get("contentType", "application/octet-stream")
                size = attachment.get("attachmentSize", 0)

                file_response = await client.get(
                    f"{self.BASE_API_URL}/{account_id}"
                    f"/folders/{folder_id}/messages/{message_id}"
                    f"/attachments/{attachment_id}",
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                )
                file_bytes = file_response.content
                logger.info("'%s' → %d bytes in memory", attachment_name, len(file_bytes))

                results.append(
                    {
                        "name": attachment_name,
                        "content_type": content_type,
                        "size": size,
                        "bytes": file_bytes,
                    }
                )

        return results

    
    # Mark as read                                                         #
    async def mark_as_read(
        self,
        account_id: str,
        message_id: str,
        access_token: str,
    ) -> bool:
        """
        Mark an email as read/seen in Zoho Mail so it is never
        picked up again by the webhook duplicate guard.
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.put(
                    f"{self.BASE_API_URL}/{account_id}/updatemessage",
                    headers={
                        "Authorization": f"Zoho-oauthtoken {access_token}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "mode": "markAsRead",
                        "messageId": [message_id],
                    },
                )
                data = response.json()
                if response.status_code == 200:
                    logger.info("Message %s marked as read", message_id)
                    return True
                else:
                    logger.warning(
                        "Failed to mark message %s as read: %s", message_id, data
                    )
                    return False
        except Exception:
            logger.exception("Exception while marking message %s as read", message_id)
            return False

    
    # Move to folder                                                       #
    async def move_message(
        self,
        account_id: str,
        message_id: str,
        destination_folder_id: str,
        access_token: str,
    ) -> bool:
        """Move an email to a different folder in Zoho Mail."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.put(
                    f"{self.BASE_API_URL}/{account_id}/updatemessage",
                    headers={
                        "Authorization": f"Zoho-oauthtoken {access_token}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "mode": "move",
                        "messageId": [message_id],
                        "folderId": destination_folder_id,
                    },
                )
                data = response.json()
                if response.status_code == 200:
                    logger.info(
                        "Message %s moved to folder %s",
                        message_id, destination_folder_id,
                    )
                    return True
                else:
                    logger.warning(
                        "Failed to move message %s: %s", message_id, data
                    )
                    return False
        except Exception:
            logger.exception("Exception while moving message %s", message_id)
            return False

    
    # Get folder ID by name                                                #
    

    async def get_folder_id_by_name(
        self,
        account_id: str,
        folder_name: str,
        access_token: str,
    ) -> str | None:
        """
        Look up a Zoho folder ID by its display name.
        Returns the folderId string, or None if not found.
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.BASE_API_URL}/{account_id}/folders",
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                )
                folders = response.json().get("data", [])
                for folder in folders:
                    if folder.get("folderName", "").lower() == folder_name.lower():
                        logger.info(
                            "Found folder '%s' → id %s",
                            folder_name, folder["folderId"],
                        )
                        return folder["folderId"]
                logger.warning("Folder '%s' not found in Zoho", folder_name)
                return None
        except Exception:
            logger.exception("Exception while looking up folder '%s'", folder_name)
            return None