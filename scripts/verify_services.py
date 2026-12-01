#!/usr/bin/env python3
"""Perform real, explicitly requested connectivity checks for configured providers."""
from pathlib import Path
import os
import requests
import sys
from dotenv import load_dotenv

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0,str(ROOT))
load_dotenv(ROOT/".env")

def main():
    failures=0
    if os.getenv("HF_TOKEN"):
        try:
            from ai.huggingface_service import explain
            answer=explain({"task":"connection_check","instruction":"Responde con una frase breve indicando que estás disponible."})
            print(f"Hugging Face: inference responded ({len(answer)} characters).")
        except Exception as exc:
            failures+=1; print(f"Hugging Face: configured but inference failed: {exc}")
    else:
        print("Hugging Face: skipped; HF_TOKEN is not configured.")

    ollama_url=os.getenv("OLLAMA_URL","http://localhost:11434").rstrip("/")
    model=os.getenv("OLLAMA_MODEL","qwen2.5:3b")
    try:
        response=requests.get(f"{ollama_url}/api/tags",timeout=4); response.raise_for_status()
        names={entry["name"] for entry in response.json().get("models",[])}
        installed=model in names
        if not installed:
            failures+=1; print(f"Ollama: API is reachable, but configured model {model} is absent.")
        else:
            from ai.ollama_service import explain
            answer=explain({"task":"connection_check","message":"Responde únicamente: Qwen disponible."})
            print(f"Ollama/Qwen: live inference responded ({len(answer)} characters).")
    except Exception as exc:
        failures+=1; print(f"Ollama: configured service check failed: {exc}")

    try:
        from rag.service import prepare_index, ask
        index=prepare_index()
        result=ask("¿Qué política de stock de seguridad indica el manual?")
        if result.get("answer") and result.get("sources"):
            print(f"RAG: retrieved {len(result['sources'])} cited chunks and generated a grounded answer; index has {index['chunks']} chunks.")
        elif result.get("sources"):
            failures+=1; print(f"RAG: retrieval works, generation is unavailable: {result.get('generation_error')}")
        else:
            failures+=1; print("RAG: no source chunks were retrieved.")
    except Exception as exc:
        failures+=1; print(f"RAG: real index/query check failed: {exc}")
    return 1 if failures else 0

if __name__=="__main__":
    raise SystemExit(main())
