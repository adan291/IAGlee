"""Skills reutilizables para AI Workspace Manager."""
from app.skills.clean_newsletters import clean_newsletters
from app.skills.organize_drive import organize_drive
from app.skills.save_invoices import save_invoices
from app.skills.remove_duplicates import remove_duplicates

SKILLS_REGISTRY = {
    "clean_newsletters": {
        "fn": clean_newsletters,
        "description": "Archiva newsletters automáticamente",
        "agent": "email_agent",
    },
    "organize_drive": {
        "fn": organize_drive,
        "description": "Organiza archivos de Drive por tipo",
        "agent": "drive_agent",
    },
    "save_invoices": {
        "fn": save_invoices,
        "description": "Etiqueta facturas y guarda adjuntos en Drive",
        "agent": "email_agent",
    },
    "remove_duplicates": {
        "fn": remove_duplicates,
        "description": "Elimina archivos duplicados en Drive",
        "agent": "drive_agent",
    },
}
