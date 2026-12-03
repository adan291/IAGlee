"""Configuración común de tests.

Se fija API_KEY vacía antes de importar la app para que la clave real de .env
no se aplique en los tests (load_dotenv no sobrescribe variables existentes).
La protección por API key se prueba aparte en test_security.py.
"""
import os

os.environ.setdefault("API_KEY", "")
