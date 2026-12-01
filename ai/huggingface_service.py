import os
import json
from huggingface_hub import InferenceClient

def explain(scenario: dict) -> str:
    token = os.getenv("HF_TOKEN")
    if not token:
        raise RuntimeError("Falta HF_TOKEN. Configura un token de Hugging Face para usar la IA en línea.")
    model = os.getenv("HF_MODEL", "Qwen/Qwen2.5-7B-Instruct")
    try:
        client = InferenceClient(model=model, token=token, timeout=30)
        answer = client.chat_completion(messages=[{"role":"system","content":"Explica inventario de forma breve y clara. No alteres cálculos."},
                                                   {"role":"user","content":json.dumps(scenario,ensure_ascii=False)}], max_tokens=350)
        content=answer.choices[0].message.content
        if not content or not content.strip():
            raise RuntimeError("Hugging Face devolvió una respuesta vacía.")
        return content
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Hugging Face no pudo completar la inferencia: {exc}") from exc
