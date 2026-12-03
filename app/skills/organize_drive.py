"""Skill: Organizar archivos de Drive por tipo."""
from google.oauth2.credentials import Credentials
from app.drive_service import list_files, move_file, get_or_create_folder
from app.ai_engine import classify_file


def organize_drive(credentials: Credentials, max_files: int = 20) -> dict:
    """Clasifica y mueve archivos a carpetas sugeridas por IA."""
    files = list_files(credentials, max_results=max_files)
    moved = []

    for f in files:
        if f["mimeType"] == "application/vnd.google-apps.folder":
            continue
        classification = classify_file(
            f["name"], f["mimeType"], f.get("size", "unknown")
        )
        folder = classification.get("suggested_folder")
        if folder:
            folder_id = get_or_create_folder(credentials, folder)
            move_file(credentials, f["id"], folder_id)
            moved.append({
                "id": f["id"],
                "name": f["name"],
                "moved_to": folder,
            })

    return {
        "skill": "organize_drive",
        "processed": len(files),
        "moved": len(moved),
        "details": moved,
    }
