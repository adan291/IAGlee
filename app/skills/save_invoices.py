"""Skill: Etiquetar facturas y guardar adjuntos en Drive."""
from google.oauth2.credentials import Credentials
from app.gmail_service import (
    list_emails, get_email_content, apply_label, get_or_create_label,
)
from app.ai_engine import classify_email


def save_invoices(credentials: Credentials, max_emails: int = 20) -> dict:
    """Encuentra facturas, las etiqueta y marca para guardar adjuntos."""
    emails = list_emails(credentials, max_results=max_emails)
    invoices = []

    label_id = get_or_create_label(credentials, "Facturas")

    for email_summary in emails:
        email = get_email_content(credentials, email_summary["id"])
        classification = classify_email(
            email["from"], email["subject"], email["body"]
        )
        if classification.get("category") == "factura":
            apply_label(credentials, email["id"], label_id)
            invoices.append({
                "id": email["id"],
                "subject": email["subject"],
                "from": email["from"],
                "drive_folder": classification.get("drive_folder", "Facturas"),
                "has_attachment": classification.get("has_attachment_to_save", False),
            })

    return {
        "skill": "save_invoices",
        "processed": len(emails),
        "invoices_found": len(invoices),
        "details": invoices,
    }
