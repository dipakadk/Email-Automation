
import logging
import time


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from services.email_services import EmailService


def run_email_service_24h(service: EmailService, check_interval: int = 60):
    """Continuously fetch unseen emails every `check_interval` seconds."""
    logger.info("Starting 24-hour email service...")
    try:
        while True:
            try:
                unseen_emails = service.fetch_unseen()
                if unseen_emails:
                    logger.info("Found %d new emails.", len(unseen_emails))
                    for email_data in unseen_emails:
                        logger.info(
                            "From: %s | Subject: %s | Date: %s",
                            email_data['from'],
                            email_data['subject'],
                            email_data['date']
                        )
                        # Optional: Add auto-reply function here

                else:
                    logger.info("No new emails.")

            except Exception as e:
                logger.exception("Error in fetching emails: %s", e)

            time.sleep(check_interval)

    except KeyboardInterrupt:
        logger.info("Email service stopped manually.")
    finally:
        service.logout()



if __name__ == "__main__":
    service = EmailService(
        server="imap.gmail.com",
        username="diadhikari10@gmail.com",
        password="rzjc fkpe jiru bvzp",
        mailbox="INBOX"
    )

    run_email_service_24h(service, check_interval=20) 