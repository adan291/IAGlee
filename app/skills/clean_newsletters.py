"""Skill: Archivar newsletters automáticamente."""
from google.oauth2.credentials import Credentials
from app.gmail_service import list_emails, get_email_content, archive_email
from app.ai_engine import classify_email


def clean_newsletters(credentials: Credentials, max_emails: int = 30) -> dict:
    """Archiva todos los correos clasificados como newsletter."""
    emails = list_emails(credentials, max_results=max_emails)
    archived = []

    for email_summary in emails:
        email = get_email_content(credentials, email_summary["id"])
        classification = classify_email(
            email["from"], email["subject"], email["body"]
        )
        if classification.get("category") == "newsletter":
            archive_email(credentials, email["id"])
            archived.append({
                "id": email["id"],
                "subject": email["subject"],
                "from": email["from"],
            })

    return {
        "skill": "clean_newsletters",
        "processed": len(emails),
        "archived": len(archived),
        "details": archived,
    }
