import logging
from typing import Dict

from src.db.database import create_table, insert_or_update_applicant, store_cv_file
from src.llm.check_task import check_task_email
from src.llm.classifier import classify_email
from src.services.email_sender import send_email
from src.templates.templates import TEMPLATES
from src.utils.github import classify_github_link

logger = logging.getLogger(__name__)

email_template_no_contact    = TEMPLATES["no_contact_number"]
email_template_no_attachment = TEMPLATES["no_attachment"]
email_ml_junior              = TEMPLATES["junior_ml_engineer"]
email_ml_intern              = TEMPLATES["ai_ml_intern"]
email_full_stack             = TEMPLATES["junior_full_stack"]
email_intern_full_stack      = TEMPLATES["intern_full_stack"]

LOGO_PATH        = "src/static/images/Palm Mind Logo.jpg"
OTHER_FOLDER_NAME = "OTHER_EMAILS"


class EmailService:
    """
    Stateless email processing service.
    All email data is supplied by the Zoho webhook handler — no IMAP connection needed.
    """

    async def _move_to_other_folder(
        self,
        zoho_client,
        account_id: str,
        message_id: str,
        access_token: str,
    ) -> None:
        """
        Resolve the OTHER_EMAILS folder ID and move the message there.
        Fails silently so it never crashes the main pipeline.
        """
        if not zoho_client or not message_id:
            return
        try:
            other_folder_id = await zoho_client.get_folder_id_by_name(
                account_id, OTHER_FOLDER_NAME, access_token
            )
            if other_folder_id:
                await zoho_client.move_message(
                    account_id=account_id,
                    message_id=message_id,
                    destination_folder_id=other_folder_id,
                    access_token=access_token,
                )
                logger.info(
                    "Message %s moved to '%s'", message_id, OTHER_FOLDER_NAME
                )
            else:
                logger.warning(
                    "Could not move message %s — folder '%s' not found",
                    message_id, OTHER_FOLDER_NAME,
                )
        except Exception:
            logger.exception(
                "Exception while moving message %s to '%s'",
                message_id, OTHER_FOLDER_NAME,
            )


    async def process_email(self, email_data: Dict) -> None:
        """
        Process a single inbound email.

        email_data keys:
            subject        (str)
            body           (str)        — plain-text body fetched from Zoho API
            sender_email   (str)
            sender_name    (str)
            attachments    (list[dict]) — each dict: filename, text, urls, payload (bytes)
            message_id     (str)        — Zoho message ID
            folder_id      (str)        — Zoho folder ID
            account_id     (str)        — Zoho account ID
            access_token   (str)        — valid Zoho OAuth token
            zoho_client    (ZohoClient) — shared client instance
        """
        subject      = email_data["subject"]
        body         = email_data["body"]
        attachments  = email_data.get("attachments", [])
        sender_email = email_data["sender_email"]
        sender_name  = email_data["sender_name"]

        # Zoho context (needed for folder moves)
        message_id   = email_data.get("message_id", "")
        account_id   = email_data.get("account_id", "")
        access_token = email_data.get("access_token", "")
        zoho_client  = email_data.get("zoho_client")

        create_table()

        # ------------------------------------------------------------------ #
        # PATH A — No attachment                                               #
        # ------------------------------------------------------------------ #
        if not attachments:
            check_github = await check_task_email(subject, body)
            logger.debug("check_task_email result: %s", check_github)

            github_task_url = (
                str(check_github.github_task_url).strip()
                if check_github.github_task_url
                else "None"
            )
            logger.info("GitHub task URL: %s", github_task_url)

            repo_type = classify_github_link(github_task_url)
            logger.info("Repo type: %s", repo_type)

            result = await classify_email(subject, body)
            logger.info("Email classification result: %s", result)

            full_name = (
                result.user_name.strip()
                if result and result.user_name
                else sender_name.strip() or "Candidate"
            )
            first_name   = full_name.split()[0]
            email_to_use = (
                result.email.lower().strip()
                if result and result.email
                else sender_email.lower().strip()
            )

            # ── No GitHub link ─────────────────────────────────────────── #
            if github_task_url == "None":
                if result and result.role == "OTHER":
                    logger.info(
                        "Non-application email from %s — moving to %s",
                        sender_email, OTHER_FOLDER_NAME,
                    )
                    await self._move_to_other_folder(
                        zoho_client, account_id, message_id, access_token
                    )
                    return

                # Application email but no CV — ask candidate to resend
                send_email(
                    email_to_use,
                    email_template_no_attachment["body"].format(first_name=first_name),
                    email_template_no_attachment["subject"],
                    image_path=LOGO_PATH,
                )
                logger.info("No-attachment reply sent to %s", email_to_use)
                return

            # ── GitHub link found ──────────────────────────────────────── #
            if repo_type == "repo":
                insert_or_update_applicant(
                    name=full_name,
                    email=sender_email,
                    task_repo=github_task_url,
                )
                logger.info("Task repo stored for %s", sender_email)
                # TODO: send task-received confirmation email
            else:
                logger.info(
                    "GitHub link is not a repo — moving %s to %s",
                    sender_email, OTHER_FOLDER_NAME,
                )
                await self._move_to_other_folder(
                    zoho_client, account_id, message_id, access_token
                )
            return

        # ------------------------------------------------------------------ #
        # PATH B — Has attachment(s)                                           #
        # Process every attachment independently (one email can carry          #
        # multiple CVs from different candidates).                             #
        # ------------------------------------------------------------------ #
        for attachment in attachments:
            combined_text = f"{body}\n{attachment['text']}\n{attachment['urls']}"
            result = await classify_email(subject, combined_text)
            logger.info("CV classification result: %s", result)

            # ── Non-application attachment → move to OTHER folder ──────── #
            if result.role == "OTHER":
                logger.info(
                    "Non-application attachment '%s' from %s — moving to %s",
                    attachment["filename"], sender_email, OTHER_FOLDER_NAME,
                )
                await self._move_to_other_folder(
                    zoho_client, account_id, message_id, access_token
                )
                continue  # check remaining attachments

            email_to_use = (
                result.email.lower().strip() if result.email else sender_email
            )
            full_name = (
                result.user_name.strip()
                if result.user_name
                else sender_name.strip() or "Candidate"
            )
            first_name = full_name.split()[0]

            # ── Missing phone number ───────────────────────────────────── #
            if not result.phone_number:
                logger.warning(
                    "No phone number in '%s' — sending follow-up to %s",
                    attachment["filename"], email_to_use,
                )
                send_email(
                    email_to_use,
                    email_template_no_contact["body"].format(first_name=first_name),
                    email_template_no_contact["subject"],
                    image_path=LOGO_PATH,
                )
                continue  # still process remaining attachments

            # ── Persist CV file ────────────────────────────────────────── #
            if attachment.get("payload"):
                store_cv_file(
                    email=email_to_use,
                    filename=attachment["filename"],
                    file_bytes=attachment["payload"],
                )

            # ── Persist applicant record ───────────────────────────────── #
            insert_or_update_applicant(
                name=full_name,
                email=email_to_use,
                phone=result.phone_number,
                linkedin=result.linkedIn,
                applied_role=result.role,
                user_github=result.user_github,
            )

            # ── Send role-specific confirmation email ──────────────────── #
            role_template_map = {
                "ML Junior":   email_ml_junior,
                "ML Intern":   email_ml_intern,
                "MERN Junior": email_full_stack,
                "MERN Intern": email_intern_full_stack,
            }
            template = role_template_map.get(result.role)
            if template:
                send_email(
                    email_to_use,
                    template["body"].format(first_name=first_name),
                    template["subject"],
                    image_path=LOGO_PATH,
                )
                logger.info(
                    "Confirmation email sent to %s for role: %s",
                    email_to_use, result.role,
                )
            else:
                logger.warning("No template found for role: %s", result.role)

            # No break — every attachment in the email is processed