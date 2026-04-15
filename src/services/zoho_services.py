import httpx
from src.core.config.settings import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()


class ZohoClient:
    BASE_AUTH_URL = "https://accounts.zoho.com/oauth/v2/token"
    BASE_API_URL  = "https://mail.zoho.com/api/accounts"

    def __init__(self):
        self.refresh_token = settings.ZOHO_REFRESH_TOKEN
        self.client_id     = settings.ZOHO_CLIENT_ID
        self.client_secret = settings.ZOHO_CLIENT_SECRET

    # Auth                                                                 
    async def get_access_token(self) -> str:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.BASE_AUTH_URL,
                params={
                    "refresh_token": self.refresh_token,
                    "client_id":     self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type":    "refresh_token",
                },
            )
            data = response.json()
            if "access_token" not in data:
                raise ValueError(
                    f"Failed to get access token from Zoho. Response: {data}\n"
                    "Make sure your OAuth client has these scopes:\n"
                    "  ZohoMail.messages.READ\n"
                    "  ZohoMail.messages.UPDATE\n"
                    "  ZohoMail.folders.READ\n"
                    "  ZohoMail.attachments.READ\n"
                    "  ZohoMail.accounts.READ"
                )
            return data["access_token"]

    async def get_account_id(self) -> str:
        access_token = await self.get_access_token()
        async with httpx.AsyncClient() as client:
            response = await client.get(
                self.BASE_API_URL,
                headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
            )
            raw_text = response.text
            logger.info("get_account_id RAW response: %s", raw_text)
            data = response.json()

            if isinstance(data, list):
                return str(data[0]["accountId"])
            if isinstance(data, dict) and isinstance(data.get("data"), list):
                return str(data["data"][0]["accountId"])
            if isinstance(data, dict) and isinstance(data.get("data"), dict):
                return str(data["data"]["accountId"])
            if isinstance(data, dict) and "accountId" in data:
                return str(data["accountId"])

            raise ValueError(f"Cannot parse accountId from Zoho response: {raw_text}")

    # ------------------------------------------------------------------ #
    # Get message metadata (validation + read-status in one call)         #
    # ------------------------------------------------------------------ #

    async def get_message_meta(
        self,
        account_id: str,
        folder_id: str,
        message_id: str,
        access_token: str,
    ) -> dict | None:
        """
        Fetch message metadata from Zoho.

        Returns:
          dict  — the 'data' object from Zoho (contains 'status', 'subject', etc.)
                  'status' == "1" means already read, "0" means unread
          None  — message ID is invalid / does not exist in Zoho
                  (caller should discard the webhook entirely)

        This replaces the old is_message_read() — it does validation AND
        read-status check in a single API call instead of two.

        Zoho endpoint:
          GET /accounts/{accountId}/folders/{folderId}/messages/{messageId}/details
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.BASE_API_URL}/{account_id}"
                    f"/folders/{folder_id}/messages/{message_id}/details",
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                )
                data = response.json()
                logger.debug("get_message_meta response: %s", data)

                # Zoho explicitly tells us the message ID doesn't exist
                if response.status_code == 400:
                    more_info = data.get("data", {}).get("moreInfo", "")
                    if "invalid" in more_info.lower():
                        logger.warning(
                            "Message %s is invalid — Zoho response: %s",
                            message_id, more_info,
                        )
                        return None  # caller must discard this webhook

                if response.status_code == 401 or self._is_scope_error(data):
                    logger.error(
                        "Scope error fetching message metadata — ensure "
                        "ZohoMail.messages.READ is granted. Response: %s", data
                    )
                    # Return a fake unread meta so we don't silently drop real emails
                    return {"status": "0"}

                if response.status_code != 200:
                    logger.warning(
                        "Unexpected status %d fetching metadata for message %s: %s",
                        response.status_code, message_id, data,
                    )
                    # Treat as unread — safer than discarding
                    return {"status": "0"}

                meta = data.get("data", {})
                logger.info(
                    "Message %s meta — status: %s, subject: %s",
                    message_id,
                    "READ" if str(meta.get("status", "0")) == "1" else "UNREAD",
                    meta.get("subject", ""),
                )
                return meta

        except Exception:
            logger.exception(
                "Exception fetching metadata for message %s — treating as unread",
                message_id,
            )
            return {"status": "0"}  # process it rather than silently drop

    # ------------------------------------------------------------------ #
    # Fetch email body                                                     #
    # ------------------------------------------------------------------ #

    async def get_message_body(
        self,
        account_id: str,
        message_id: str,
        access_token: str,
        folder_id: str = "",
    ) -> str:
        """
        Fetch the HTML/plain-text body of a Zoho mail message.

        Correct endpoint (folder_id required — without it Zoho returns
        URL_RULE_NOT_CONFIGURED 404):
          GET /accounts/{accountId}/folders/{folderId}/messages/{messageId}/content
        """
        try:
            if not folder_id:
                logger.warning(
                    "get_message_body called without folder_id for message %s "
                    "— body will be empty.",
                    message_id,
                )
                return ""

            async with httpx.AsyncClient(timeout=15.0) as client:
                url = (
                    f"{self.BASE_API_URL}/{account_id}"
                    f"/folders/{folder_id}/messages/{message_id}/content"
                )
                response = await client.get(
                    url,
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                )
                raw = response.text
                logger.debug("get_message_body RAW response: %s", raw[:500])

                if response.status_code == 401:
                    logger.error(
                        "Scope error fetching message body — ensure "
                        "ZohoMail.messages.READ is granted."
                    )
                    return ""

                data = response.json()

                if self._is_scope_error(data):
                    logger.error("Scope error fetching message body. Response: %s", data)
                    return ""

                content_obj = data.get("data", {})

                if isinstance(content_obj, str):
                    body = content_obj
                elif isinstance(content_obj, dict):
                    body = (
                        content_obj.get("content")
                        or content_obj.get("htmlContent")
                        or content_obj.get("summary")
                        or ""
                    )
                else:
                    body = ""

                logger.info("Fetched message body: %d chars", len(body))

                if not body:
                    logger.warning(
                        "Body is empty for message %s. Full response: %s",
                        message_id, raw[:1000],
                    )

                return body

        except Exception:
            logger.exception(
                "Exception while fetching message body for %s", message_id
            )
            return ""

    # ------------------------------------------------------------------ #
    # Fetch attachments                                                    #
    # ------------------------------------------------------------------ #

    async def get_attachments_as_bytes(
        self,
        account_id: str,
        folder_id: str,
        message_id: str,
        access_token: str,
    ) -> list[dict]:
        """Download all non-inline attachments for a message."""
        results = []

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                info_response = await client.get(
                    f"{self.BASE_API_URL}/{account_id}"
                    f"/folders/{folder_id}/messages/{message_id}/attachmentinfo"
                    f"?includeInline=false",
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                )
                info_data = info_response.json()
                logger.debug("attachmentinfo response: %s", info_data)

                if info_response.status_code == 401 or self._is_scope_error(info_data):
                    logger.error(
                        "Scope error fetching attachment info — ensure "
                        "ZohoMail.attachments.READ is granted. Response: %s", info_data
                    )
                    return results

                attachments = info_data.get("data", {}).get("attachments", [])
                logger.info("Found %d attachment(s)", len(attachments))

                for attachment in attachments:
                    attachment_id   = attachment["attachmentId"]
                    attachment_name = attachment["attachmentName"]
                    content_type    = attachment.get("contentType", "application/octet-stream")
                    size            = attachment.get("attachmentSize", 0)

                    file_response = await client.get(
                        f"{self.BASE_API_URL}/{account_id}"
                        f"/folders/{folder_id}/messages/{message_id}"
                        f"/attachments/{attachment_id}",
                        headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                    )
                    file_bytes = file_response.content
                    logger.info(
                        "'%s' → %d bytes in memory", attachment_name, len(file_bytes)
                    )

                    results.append(
                        {
                            "name":         attachment_name,
                            "content_type": content_type,
                            "size":         size,
                            "bytes":        file_bytes,
                        }
                    )

        except Exception:
            logger.exception(
                "Exception while fetching attachments for message %s", message_id
            )

        return results

    # ------------------------------------------------------------------ #
    # Mark as read                                                         #
    # ------------------------------------------------------------------ #

    async def mark_as_read(
        self,
        account_id: str,
        message_id: str,
        access_token: str,
    ) -> bool:
        """Mark an email as read in Zoho Mail."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.put(
                    f"{self.BASE_API_URL}/{account_id}/updatemessage",
                    headers={
                        "Authorization": f"Zoho-oauthtoken {access_token}",
                        "Content-Type":  "application/json",
                    },
                    json={
                        "mode":      "markAsRead",
                        "messageId": [message_id],
                    },
                )
                data = response.json()
                logger.debug("mark_as_read response: %s", data)

                if response.status_code == 200:
                    logger.info("Message %s marked as read", message_id)
                    return True

                if self._is_scope_error(data):
                    logger.error(
                        "Cannot mark message as read — missing "
                        "ZohoMail.messages.UPDATE scope. Response: %s", data
                    )
                    return False

                logger.warning(
                    "Failed to mark message %s as read: %s", message_id, data
                )
                return False

        except httpx.TimeoutException:
            logger.warning("Timeout marking message %s as read — skipping", message_id)
            return False
        except Exception:
            logger.exception("Exception while marking message %s as read", message_id)
            return False

    # Move to folder                                                       #
    # ------------------------------------------------------------------ #

    async def move_message(
        self,
        account_id: str,
        message_id: str,
        destination_folder_id: str,
        access_token: str,
    ) -> bool:
        """
        Move an email to a different folder in Zoho Mail.

        Correct Zoho API payload:
          mode          → "moveMessage"
          destfolderId  → destination folder id
          messageId     → list of message id strings
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                payload = {
                    "mode":         "moveMessage",
                    "destfolderId": str(destination_folder_id),
                    "messageId":    [str(message_id)],
                }
                logger.debug("move_message payload: %s", payload)

                response = await client.put(
                    f"{self.BASE_API_URL}/{account_id}/updatemessage",
                    headers={
                        "Authorization": f"Zoho-oauthtoken {access_token}",
                        "Content-Type":  "application/json",
                    },
                    json=payload,
                )
                data = response.json()
                logger.debug("move_message response: %s", data)

                if response.status_code == 200:
                    logger.info(
                        "Message %s moved to folder %s",
                        message_id, destination_folder_id,
                    )
                    return True

                if self._is_scope_error(data):
                    logger.error(
                        "Cannot move message — missing ZohoMail.messages.UPDATE "
                        "scope. Response: %s", data
                    )
                    return False

                logger.warning("Failed to move message %s: %s", message_id, data)
                return False

        except Exception:
            logger.exception("Exception while moving message %s", message_id)
            return False

    # ------------------------------------------------------------------ #
    # Get folder ID by name                                                #
    # ------------------------------------------------------------------ #

    async def get_folder_id_by_name(
        self,
        account_id: str,
        folder_name: str,
        access_token: str,
    ) -> str | None:
        """Look up a Zoho folder ID by its display name (case-insensitive)."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f"{self.BASE_API_URL}/{account_id}/folders",
                    headers={"Authorization": f"Zoho-oauthtoken {access_token}"},
                )
                data = response.json()

                if response.status_code == 401 or self._is_scope_error(data):
                    logger.error(
                        "Cannot list folders — missing ZohoMail.folders.READ "
                        "scope. Response: %s", data
                    )
                    return None

                folders   = data.get("data", [])
                available = [f.get("folderName", "") for f in folders]
                logger.info("Available Zoho folders: %s", available)

                for folder in folders:
                    if folder.get("folderName", "").lower() == folder_name.lower():
                        logger.info(
                            "Found folder '%s' → id %s",
                            folder_name, folder["folderId"],
                        )
                        return str(folder["folderId"])

                logger.warning(
                    "Folder '%s' not found in Zoho. Available folders: %s",
                    folder_name, available,
                )
                return None

        except Exception:
            logger.exception("Exception while looking up folder '%s'", folder_name)
            return None

    # ------------------------------------------------------------------ #
    # Helpers                                                              #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _is_scope_error(data) -> bool:
        """Return True if the Zoho response indicates an OAuth scope/auth error."""
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict) and (
                    item.get("errorCode") == "INVALID_OAUTHSCOPE"
                    or item.get("authFail") == "true"
                ):
                    return True
        if isinstance(data, dict):
            return (
                data.get("errorCode") == "INVALID_OAUTHSCOPE"
                or data.get("authFail") == "true"
            )
        return False