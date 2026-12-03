"""Hook: Clasificar correos nuevos automáticamente."""
from app.ai_engine import classify_email


def on_new_email(email_data: dict, **kwargs) -> dict:
    """Clasifica un correo nuevo cuando llega."""
    if not email_data:
        return {"status": "skip", "reason": "sin datos"}

    classification = classify_email(
        email_data.get("from", ""),
        email_data.get("subject", ""),
        email_data.get("body", ""),
    )
    return {
        "status": "classified",
        "email_id": email_data.get("id"),
        "classification": classification,
    }
