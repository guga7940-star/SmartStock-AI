#!/usr/bin/env python3
"""Securely save a Groq API key to the ignored local .env file."""
from getpass import getpass
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
env_path = ROOT / ".env"
if not env_path.exists():
    raise SystemExit("No existe .env. Ejecuta ./start.sh o copia .env.example a .env primero.")

api_key = getpass("Groq API key (input hidden): ").strip()
if not api_key:
    raise SystemExit("No se guardó una clave vacía.")

lines = env_path.read_text(encoding="utf-8").splitlines()
for index, line in enumerate(lines):
    if line.partition("=")[0].strip() == "GROQ_API_KEY":
        lines[index] = f"GROQ_API_KEY={api_key}"
        break
else:
    lines.append(f"GROQ_API_KEY={api_key}")

env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
os.chmod(env_path, 0o600)
print("GROQ_API_KEY saved to .env with owner-only permissions. The key was not displayed.")
