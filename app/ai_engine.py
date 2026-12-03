"""Motor de IA con soporte dual: Google Gemini + Ollama (fallback)."""
import json
import logging
import httpx
from app.config import AI_PROVIDER, GEMINI_API_KEY, OLLAMA_URL, OLLAMA_MODEL

logger = logging.getLogger(__name__)

# Estado del provider actual
_current_provider: str = AI_PROVIDER
_gemini_failures: int = 0
_GEMINI_MAX_FAILURES: int = 3


def get_current_provider() -> str:
    """Retorna el provider de IA activo."""
    return _current_provider


def get_provider_status() -> dict:
    """Retorna el estado de los providers de IA."""
    return {
        "active_provider": _current_provider,
        "configured_provider": AI_PROVIDER,
        "gemini_failures": _gemini_failures,
        "gemini_available": GEMINI_API_KEY is not None,
        "ollama_url": OLLAMA_URL,
        "ollama_model": OLLAMA_MODEL,
    }


def _switch_to_ollama(reason: str) -> None:
    """Cambia al provider Ollama cuando Gemini falla."""
    global _current_provider
    if _current_provider != "ollama":
        _current_provider = "ollama"
        logger.warning(f"⚠️ Cambiando a Ollama: {reason}")


def _ask_gemini(prompt: str) -> dict:
    """Envía prompt a Google Gemini y retorna JSON."""
    global _gemini_failures
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    try:
        resp = httpx.post(url, json=payload, timeout=30.0)
        if resp.status_code == 429:
            _gemini_failures += 1
            _switch_to_ollama(f"Rate limit alcanzado ({_gemini_failures} fallos)")
            raise RateLimitError("Gemini rate limit alcanzado")
        resp.raise_for_status()
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        _gemini_failures = max(0, _gemini_failures - 1)
        return json.loads(text)
    except (httpx.HTTPStatusError, KeyError, json.JSONDecodeError) as e:
        _gemini_failures += 1
        if _gemini_failures >= _GEMINI_MAX_FAILURES:
            _switch_to_ollama(f"Demasiados fallos consecutivos: {e}")
        raise


def _ask_ollama(prompt: str) -> dict:
    """Envía prompt a Ollama local y retorna JSON."""
    # Intentar primero con /api/chat (Ollama moderno)
    chat_url = f"{OLLAMA_URL}/api/chat"
    chat_payload = {
        "model": OLLAMA_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.1},
    }
    try:
        resp = httpx.post(chat_url, json=chat_payload, timeout=120.0)
        resp.raise_for_status()
        text = resp.json().get("message", {}).get("content", "{}")
        return json.loads(text)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            # Fallback a /api/generate (Ollama legacy)
            gen_url = f"{OLLAMA_URL}/api/generate"
            gen_payload = {
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1},
            }
            resp = httpx.post(gen_url, json=gen_payload, timeout=120.0)
            resp.raise_for_status()
            text = resp.json().get("response", "{}")
            return json.loads(text)
        raise RuntimeError(f"Error de Ollama: {e}")
    except httpx.ConnectError:
        raise ConnectionError(
            "Ollama no está corriendo. Inícialo con: ollama serve"
        )
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Error de Ollama: {e}")


class RateLimitError(Exception):
    """Error cuando se alcanza el límite de requests."""
    pass


def _ask_ai(prompt: str) -> dict:
    """Envía prompt al provider activo. Si Gemini falla, usa Ollama como fallback."""
    global _current_provider

    if _current_provider == "gemini" and GEMINI_API_KEY:
        try:
            return _ask_gemini(prompt)
        except RateLimitError:
            logger.info("Gemini agotado, intentando con Ollama...")
        except Exception as e:
            logger.warning(f"Error en Gemini: {e}, intentando Ollama...")

    # Fallback a Ollama
    try:
        result = _ask_ollama(prompt)
        if _current_provider != "ollama":
            _switch_to_ollama("Fallback automático")
        return result
    except ConnectionError:
        # Si Ollama tampoco está disponible, reintentar Gemini
        if GEMINI_API_KEY and _current_provider == "ollama":
            logger.info("Ollama no disponible, reintentando Gemini...")
            _current_provider = "gemini"
            return _ask_gemini(prompt)
        raise RuntimeError(
            "No hay provider de IA disponible. "
            "Configura GEMINI_API_KEY o inicia Ollama (ollama serve)."
        )


def reset_provider() -> str:
    """Resetea al provider configurado originalmente."""
    global _current_provider, _gemini_failures
    _current_provider = AI_PROVIDER
    _gemini_failures = 0
    logger.info(f"Provider reseteado a: {_current_provider}")
    return _current_provider


# ─── Prompts ────────────────────────────────────────────

CLASSIFY_EMAIL_PROMPT = """Analiza este correo y devuelve un JSON con:
- "category": una de [factura, newsletter, trabajo, personal, spam, importante, otro]
- "action": una de [label, archive, delete, keep]
- "label": nombre de etiqueta sugerida (ej: "Facturas", "Newsletters")
- "summary": resumen en 1-2 frases
- "has_attachment_to_save": true/false (si tiene adjuntos importantes)
- "drive_folder": carpeta sugerida en Drive si hay adjunto (ej: "Facturas/2024")

Responde SOLO con JSON válido, sin texto adicional.

Correo:
De: {sender}
Asunto: {subject}
Contenido: {body}
"""

CLASSIFY_FILE_PROMPT = """Analiza este archivo y devuelve un JSON con:
- "category": una de [documento, imagen, video, codigo, presentacion, hoja_calculo, otro]
- "suggested_folder": carpeta sugerida (ej: "Trabajo/Proyectos", "Personal/Fotos")
- "suggested_name": nombre sugerido si el actual es poco descriptivo, o null
- "is_duplicate_candidate": true/false

Responde SOLO con JSON válido, sin texto adicional.

Archivo:
Nombre: {name}
Tipo: {mime_type}
Tamaño: {size}
"""

NATURAL_COMMAND_PROMPT = """Eres un asistente de gestión de Google Workspace.
El usuario te da instrucciones en lenguaje natural. Devuelve un JSON con:
- "service": "gmail" o "drive"
- "action": la acción a realizar
- "params": parámetros necesarios

Acciones disponibles para gmail: list, search, archive_old, delete_newsletters, label_all, summarize
Acciones disponibles para drive: list, organize, find_duplicates, clean_old, move

Responde SOLO con JSON válido.

Instrucción del usuario: {instruction}
"""


# ─── Funciones públicas ─────────────────────────────────

def analyze_emails_batch(emails_data: list[dict], prompt_template: str, **kwargs) -> list[dict]:
    """Envía un lote de correos al Motor IA y retorna las acciones sugeridas.

    Formatea el prompt con los datos de correos y variables adicionales,
    envía al Motor IA, y parsea la respuesta JSON. Si la respuesta es
    inválida, retorna lista vacía y registra en log.
    """
    try:
        prompt = prompt_template.format(emails_json=json.dumps(emails_data, ensure_ascii=False), **kwargs)
        response = _ask_ai(prompt)

        if isinstance(response, list):
            return response

        if isinstance(response, dict):
            for key in ("items", "emails", "results", "data"):
                if key in response and isinstance(response[key], list):
                    return response[key]

        logger.warning("Respuesta inesperada del Motor IA en analyze_emails_batch: %s", type(response).__name__)
        return []
    except RateLimitError:
        raise
    except Exception as e:
        logger.error("Error en analyze_emails_batch: %s", e)
        return []


def classify_email(sender: str, subject: str, body: str) -> dict:
    """Clasifica un correo y sugiere acciones."""
    prompt = CLASSIFY_EMAIL_PROMPT.format(sender=sender, subject=subject, body=body[:2000])
    return _ask_ai(prompt)


def classify_file(name: str, mime_type: str, size: str) -> dict:
    """Clasifica un archivo y sugiere organización."""
    prompt = CLASSIFY_FILE_PROMPT.format(name=name, mime_type=mime_type, size=size)
    return _ask_ai(prompt)


def parse_natural_command(instruction: str) -> dict:
    """Interpreta un comando en lenguaje natural."""
    prompt = NATURAL_COMMAND_PROMPT.format(instruction=instruction)
    return _ask_ai(prompt)
