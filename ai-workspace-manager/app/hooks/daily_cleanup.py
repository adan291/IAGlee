"""Hook: Limpieza diaria de Gmail y Drive."""
from google.oauth2.credentials import Credentials
from app.agents.email_agent import EmailAgent
from app.agents.drive_agent import DriveAgent
from app.steering.loader import load_rules


def daily_cleanup(credentials_data: dict, **kwargs) -> dict:
    """Ejecuta limpieza diaria: archiva newsletters y detecta duplicados."""
    credentials = credentials_data.get("credentials")
    if not credentials:
        return {"status": "skip", "reason": "sin credenciales"}

    rules = load_rules()
    results = {}

    # Limpiar newsletters
    email_agent = EmailAgent(credentials, rules)
    email_result = email_agent.execute("clean_newsletters", {"max": 20})
    results["email"] = email_result.to_dict()

    # Detectar duplicados en Drive
    drive_agent = DriveAgent(credentials, rules)
    drive_result = drive_agent.execute("find_duplicates")
    results["drive"] = drive_result.to_dict()

    return {"status": "ok", "results": results}
