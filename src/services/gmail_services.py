import base64
import logging

import httpx

from src.core.config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class GmailAuthError(Exception):
    """Raised when the Gmail refresh token is invalid, expired or revoked."""


def _safe_json(response: httpx.Response) -> dict:
    try:
        data = response.json()
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def _b64url_decode(encoded: str) -> bytes:
    return base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))


class GmailClient:
    BASE_AUTH_URL = "https://oauth2.googleapis.com/token"
    BASE_API_URL = "https://gmail.googleapis.com/gmail/v1/users/me"

    def __init__(self):
        self.client_id = settings.GMAIL_CLIENT_ID
        self.client_secret = settings.GMAIL_CLIENT_SECRET
        self.refresh_token = settings.GMAIL_REFRESH_TOKEN

    # ------------------------------------------------------------------ auth
    async def get_access_token(self) -> str:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                self.BASE_AUTH_URL,
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": self.refresh_token,
                    "grant_type": "refresh_token",
                },
            )

        data = _safe_json(response)
        if response.status_code == 200 and data.get("access_token"):
            return data["access_token"]

        error = data.get("error", "unknown_error")
        description = data.get("error_description", "No description returned")

        if error == "invalid_grant":
            raise GmailAuthError(
                "Gmail refresh token is expired or revoked. Run generate_gmail_token.py "
                "and update GMAIL_REFRESH_TOKEN in .env. If your OAuth consent screen is "
                "in 'Testing' mode, refresh tokens expire after 7 days - publish the app "
                "to 'In production' to avoid this."
            )
        if error == "invalid_client":
            raise GmailAuthError(
                "Gmail client credentials are invalid. Verify GMAIL_CLIENT_ID and "
                "GMAIL_CLIENT_SECRET match the OAuth client used to create the refresh token."
            )
        raise GmailAuthError(f"Failed to refresh Gmail access token: {error} - {description}")

    async def get_account_id(self) -> str:
        return settings.GMAIL_EMAIL

    def _headers(self, access_token: str) -> dict:
        return {"Authorization": f"Bearer {access_token}"}

    def _json_headers(self, access_token: str) -> dict:
        return {**self._headers(access_token), "Content-Type": "application/json"}

    # --------------------------------------------------------- history / watch
    async def get_history_message_ids(self, start_history_id: str, access_token: str) -> list[str]:
        message_ids: list[str] = []
        page_token = None

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                params = {
                    "startHistoryId": start_history_id,
                    "historyTypes": "messageAdded",
                    "maxResults": 500,
                }
                if page_token:
                    params["pageToken"] = page_token

                response = await client.get(
                    f"{self.BASE_API_URL}/history",
                    headers=self._headers(access_token),
                    params=params,
                )

                if response.status_code == 404:
                    raise ValueError(
                        "Gmail history ID expired or is invalid. "
                        "A full Gmail synchronization is required."
                    )

                response.raise_for_status()
                data = response.json()

                for history in data.get("history", []):
                    for added in history.get("messagesAdded", []):
                        message_id = added.get("message", {}).get("id")
                        if message_id:
                            message_ids.append(message_id)

                page_token = data.get("nextPageToken")
                if not page_token:
                    break

        # de-duplicate while preserving order
        return list(dict.fromkeys(message_ids))

    async def start_gmail_watch(self, access_token: str, topic_name: str) -> dict:
        """
        topic_name must be the full path, e.g.
        projects/<project-id>/topics/gmail-notifications

        The topic must grant gmail-api-push@system.gserviceaccount.com
        the 'Pub/Sub Publisher' role.

        Returns {"historyId": "...", "expiration": "<ms epoch>"}. The watch lasts
        ~7 days, so call this again at least once a day.
        """
        payload = {
            "topicName": topic_name,
            "labelIds": ["INBOX"],
            "labelFilterBehavior": "INCLUDE",
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{self.BASE_API_URL}/watch",
                headers=self._json_headers(access_token),
                json=payload,
            )

        if response.status_code != 200:
            raise RuntimeError(
                f"Gmail watch failed ({response.status_code}): {response.text}"
            )
        return response.json()

    async def stop_gmail_watch(self, access_token: str) -> bool:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{self.BASE_API_URL}/stop",
                headers=self._headers(access_token),
            )
        return response.status_code in (200, 204)

    # ------------------------------------------------------------- messages
    async def list_unread_message_ids(self, access_token: str) -> list[str]:
        message_ids: list[str] = []
        page_token = None

        async with httpx.AsyncClient(timeout=20.0) as client:
            while True:
                params = {"q": "is:unread in:inbox", "maxResults": 500}
                if page_token:
                    params["pageToken"] = page_token

                response = await client.get(
                    f"{self.BASE_API_URL}/messages",
                    headers=self._headers(access_token),
                    params=params,
                )
                response.raise_for_status()
                data = _safe_json(response)
                message_ids.extend(
                    item["id"]
                    for item in data.get("messages", [])
                    if item.get("id")
                )

                page_token = data.get("nextPageToken")
                if not page_token:
                    break

        return list(dict.fromkeys(message_ids))

    async def get_message_meta(
        self, account_id: str, folder_id: str, message_id: str, access_token: str
    ) -> dict | None:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{self.BASE_API_URL}/messages/{message_id}",
                headers=self._headers(access_token),
                params={"format": "metadata", "metadataHeaders": ["Subject", "From"]},
            )

        if response.status_code == 404:
            return None
        data = _safe_json(response)
        if response.status_code != 200:
            logger.warning("Gmail message metadata failed: %s", data)
            return None

        headers = {
            h["name"].lower(): h.get("value", "")
            for h in data.get("payload", {}).get("headers", [])
        }
        label_ids = data.get("labelIds", [])
        return {
            "status": "1" if "UNREAD" not in label_ids else "0",
            "subject": headers.get("subject", ""),
            "from": headers.get("from", ""),
        }

    async def get_message_body(
        self, account_id: str, message_id: str, access_token: str, folder_id: str = ""
    ) -> str:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{self.BASE_API_URL}/messages/{message_id}",
                headers=self._headers(access_token),
                params={"format": "full"},
            )

        data = _safe_json(response)
        if response.status_code != 200:
            logger.warning("Gmail message body failed: %s", data)
            return ""

        plain_parts: list[str] = []
        html_parts: list[str] = []

        def collect(part: dict) -> None:
            mime_type = part.get("mimeType", "")
            encoded = (part.get("body") or {}).get("data")
            # Skip attachments - only inline text bodies
            if encoded and not part.get("filename"):
                try:
                    text = _b64url_decode(encoded).decode("utf-8", errors="replace")
                except Exception:
                    text = ""
                if text:
                    if mime_type == "text/plain":
                        plain_parts.append(text)
                    elif mime_type == "text/html":
                        html_parts.append(text)
            for child in part.get("parts", []) or []:
                collect(child)

        collect(data.get("payload", {}))

        if plain_parts:
            return "\n".join(plain_parts)
        if html_parts:
            return "\n".join(html_parts)
        return ""

    async def get_attachments_as_bytes(
        self, account_id: str, folder_id: str, message_id: str, access_token: str
    ) -> list[dict]:
        results: list[dict] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self.BASE_API_URL}/messages/{message_id}",
                headers=self._headers(access_token),
                params={"format": "full"},
            )
            data = _safe_json(response)
            if response.status_code != 200:
                logger.warning("Gmail attachment lookup failed: %s", data)
                return []

            def flatten(part: dict) -> list[dict]:
                found: list[dict] = []
                if part.get("filename") and (part.get("body") or {}).get("attachmentId"):
                    found.append(part)
                for child in part.get("parts", []) or []:
                    found.extend(flatten(child))
                return found

            for part in flatten(data.get("payload", {})):
                attachment_id = part["body"]["attachmentId"]
                download = await client.get(
                    f"{self.BASE_API_URL}/messages/{message_id}/attachments/{attachment_id}",
                    headers=self._headers(access_token),
                )
                if download.status_code != 200:
                    logger.warning("Attachment '%s' download failed", part["filename"])
                    continue

                file_bytes = _b64url_decode(_safe_json(download).get("data", ""))
                results.append(
                    {
                        "name": part["filename"],
                        "bytes": file_bytes,
                        "content_type": part.get("mimeType", "application/octet-stream"),
                        "size": len(file_bytes),
                    }
                )

        return results

    # ---------------------------------------------------------- label actions
    async def mark_as_read(self, account_id: str, message_id: str, access_token: str) -> bool:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{self.BASE_API_URL}/messages/{message_id}/modify",
                headers=self._json_headers(access_token),
                json={"removeLabelIds": ["UNREAD"]},
            )
        if response.status_code == 200:
            logger.info("Gmail message %s marked as read", message_id)
            return True
        logger.warning("Failed to mark Gmail message %s as read: %s", message_id, response.text)
        return False

    async def move_message(
        self, account_id: str, message_id: str, destination_folder_id: str, access_token: str
    ) -> bool:
        label_id = destination_folder_id
        if not label_id.startswith("Label_"):
            label_id = await self.get_folder_id_by_name(account_id, destination_folder_id, access_token)
        if not label_id:
            return False
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{self.BASE_API_URL}/messages/{message_id}/modify",
                headers=self._json_headers(access_token),
                json={"addLabelIds": [label_id], "removeLabelIds": ["INBOX"]},
            )
        return response.status_code == 200

    async def get_folder_id_by_name(
        self, account_id: str, folder_name: str, access_token: str
    ) -> str | None:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                f"{self.BASE_API_URL}/labels",
                headers=self._headers(access_token),
            )
            data = _safe_json(response)
            if response.status_code != 200:
                logger.warning("Gmail label list failed: %s", data)
                return None

            for label in data.get("labels", []):
                if label.get("name", "").lower() == folder_name.lower():
                    return label["id"]

            create = await client.post(
                f"{self.BASE_API_URL}/labels",
                headers=self._json_headers(access_token),
                json={
                    "name": folder_name,
                    "labelListVisibility": "labelShow",
                    "messageListVisibility": "show",
                },
            )
            if create.status_code == 200:
                return create.json().get("id")
            logger.warning("Gmail label create failed: %s", create.text)
            return None