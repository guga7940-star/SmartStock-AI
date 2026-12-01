#!/usr/bin/env python3
"""Securely write an interactive Hugging Face token into the ignored .env file."""
from getpass import getpass
from pathlib import Path
import os

ROOT=Path(__file__).resolve().parents[1]
env_file=ROOT/".env"
example=ROOT/".env.example"
if not env_file.exists():
    env_file.write_text(example.read_text(encoding="utf-8"),encoding="utf-8")
os.chmod(env_file,0o600)
token=getpass("Hugging Face token (input hidden): ").strip()
if not token:
    print("No token entered; .env was left unchanged.")
    raise SystemExit(1)
lines=env_file.read_text(encoding="utf-8").splitlines()
for index,line in enumerate(lines):
    if line.partition("=")[0].strip()=="HF_TOKEN":
        lines[index]="HF_TOKEN="+token
        break
else:
    lines.append("HF_TOKEN="+token)
env_file.write_text("\n".join(lines)+"\n",encoding="utf-8")
os.chmod(env_file,0o600)
print("HF_TOKEN saved to .env with owner-only permissions. The token was not displayed.")
