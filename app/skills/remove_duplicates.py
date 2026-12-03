"""Skill: Eliminar archivos duplicados en Drive."""
from google.oauth2.credentials import Credentials
from app.drive_service import find_duplicates, delete_file


def remove_duplicates(credentials: Credentials) -> dict:
    """Encuentra duplicados y elimina las copias más antiguas."""
    dupes = find_duplicates(credentials)
    removed = []

    for name, items in dupes.items():
        sorted_items = sorted(
            items,
            key=lambda x: x.get("modifiedTime", ""),
            reverse=True,
        )
        # Mantener el más reciente, eliminar el resto
        for item in sorted_items[1:]:
            delete_file(credentials, item["id"])
            removed.append({
                "id": item["id"],
                "name": name,
                "modified": item.get("modifiedTime", ""),
            })

    return {
        "skill": "remove_duplicates",
        "duplicate_groups": len(dupes),
        "removed": len(removed),
        "details": removed,
    }
