import os
import json
import requests

def explain(scenario: dict | str) -> str:
    url = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    system_prompt=("Responde exclusivamente usando retrieved_context. Si el contexto no contiene la respuesta, di que el manual no contiene información suficiente. Cita las páginas indicadas."
                   if isinstance(scenario,dict) and "retrieved_context" in scenario else "Explica inventario de forma breve y clara. No alteres cálculos.")
    try:
        response = requests.post(f"{url}/api/chat", json={"model": model, "stream": False,
              "messages": [{"role":"system","content":system_prompt},
                           {"role":"user","content":scenario if isinstance(scenario,str) else json.dumps(scenario,ensure_ascii=False)}]}, timeout=40)
        response.raise_for_status()
        content=response.json()["message"]["content"]
        if not isinstance(content,str) or not content.strip():
            raise RuntimeError("Ollama devolvió una respuesta vacía o no válida.")
        return content
    except RuntimeError:
        raise
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError(f"Ollama no está disponible o falló la inferencia: {exc}") from exc
