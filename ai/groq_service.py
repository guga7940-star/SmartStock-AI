"""Online explanations using Groq's OpenAI-compatible chat completions API."""
import json
import os

import requests

API_URL = "https://api.groq.com/openai/v1/chat/completions"


def explain(scenario: dict | str) -> str:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "Falta GROQ_API_KEY. Crea una clave en GroqCloud y configúrala en .env para usar la IA en línea."
        )

    model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
    try:
        response = requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": "Explica inventario de forma breve y clara. No alteres cálculos."},
                    {"role": "user", "content": scenario if isinstance(scenario, str) else json.dumps(scenario, ensure_ascii=False)},
                ],
                "max_tokens": 350,
            },
            timeout=30,
        )
        if response.status_code == 401:
            raise RuntimeError("Groq rechazó GROQ_API_KEY. Comprueba que la clave sea válida y esté activa.")
        if response.status_code == 429:
            raise RuntimeError(
                "Groq alcanzó el límite de uso de tu nivel gratuito. Espera a que se restablezca el límite "
                "o revisa la cuota de tu cuenta."
            )
        if response.status_code in (402, 403):
            raise RuntimeError(
                "Groq no autorizó esta solicitud para tu cuenta o modelo. Revisa el acceso al modelo y la cuota "
                "en GroqCloud."
            )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("Groq devolvió una respuesta vacía.")
        return content.strip()
    except RuntimeError:
        raise
    except requests.Timeout as exc:
        raise RuntimeError("Groq tardó demasiado en responder. Inténtalo de nuevo.") from exc
    except requests.RequestException as exc:
        response = exc.response
        detail = response.text if response is not None else str(exc)
        detail = " ".join(detail.split())
        if len(detail) > 400:
            detail = detail[:397] + "..."
        raise RuntimeError(f"Groq no pudo completar la inferencia: {detail}") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("Groq devolvió una respuesta con formato inesperado.") from exc
