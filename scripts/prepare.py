#!/usr/bin/env python3
"""Idempotently prepare local config, SQLite, demo assets and the RAG index."""
from __future__ import annotations
import argparse
import csv
import os
from pathlib import Path
import runpy
import shutil
import sys
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0,str(ROOT))

def main() -> int:
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-rag-unavailable",action="store_true",help="Continue when the local embedding model/index cannot be prepared.")
    args=parser.parse_args()
    env_path=ROOT/".env"
    if not env_path.exists():
        shutil.copyfile(ROOT/".env.example",env_path)
        os.chmod(env_path,0o600)
        print("Created .env from .env.example; no secrets were added.")

    from dotenv import load_dotenv
    load_dotenv(env_path,override=False)
    required=["DATABASE_URL","API_URL","GROQ_MODEL","OLLAMA_URL","OLLAMA_MODEL","RAG_EMBEDDING_MODEL","RAG_PDF_PATH","RAG_CHROMA_PATH"]
    missing=[key for key in required if not os.getenv(key," ").strip()]
    if missing:
        print("Missing required configuration values: "+", ".join(missing),file=sys.stderr)
        return 2
    database_url=os.environ["DATABASE_URL"]
    if not database_url.startswith("sqlite:"):
        print("DATABASE_URL must point to SQLite for this local setup.",file=sys.stderr)
        return 2
    for key in ("API_URL","OLLAMA_URL"):
        parsed=urlparse(os.environ[key])
        if parsed.scheme not in ("http","https") or not parsed.netloc:
            print(f"{key} must be an http(s) URL.",file=sys.stderr)
            return 2
    if not os.getenv("GROQ_API_KEY"):
        print("Groq: GROQ_API_KEY is not configured; the online assistant will return a clear 503 until you add it to .env.")

    csv_files=(ROOT/"data/products_demo.csv",ROOT/"data/sales_demo.csv")
    demo_invalid=any(not path.exists() for path in csv_files)
    if not demo_invalid:
        try:
            with csv_files[0].open(encoding="utf-8") as source:
                first=next(csv.DictReader(source))
                int(first["lead_time_days"])
            with csv_files[1].open(encoding="utf-8") as source:
                first_sale=next(csv.DictReader(source))
                float(first_sale["precio_unitario"])
        except (OSError,KeyError,StopIteration,ValueError):
            demo_invalid=True
    if demo_invalid:
        runpy.run_path(str(ROOT/"data/generate_demo.py"),run_name="__main__")
    pdf=Path(os.getenv("RAG_PDF_PATH","data/manual_politicas_demo.pdf"))
    if not pdf.is_absolute(): pdf=ROOT/pdf
    manual=ROOT/"data/manual_politicas_demo.md"
    generator=ROOT/"data/create_manual_pdf.py"
    bundled_pdf=ROOT/"data/manual_politicas_demo.pdf"
    if not bundled_pdf.exists() or manual.stat().st_mtime>bundled_pdf.stat().st_mtime:
        runpy.run_path(str(generator),run_name="__main__")
    if pdf.resolve()!=bundled_pdf.resolve() and (not pdf.exists() or manual.stat().st_mtime>pdf.stat().st_mtime):
        pdf.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(bundled_pdf,pdf)
    if not pdf.exists():
        print(f"Configured policy PDF does not exist: {pdf}",file=sys.stderr)
        return 2
    if not bundled_pdf.exists() or manual.stat().st_mtime>bundled_pdf.stat().st_mtime:
        print(f"Generated policy PDF: {pdf}")

    from database.connection import Base,engine
    Base.metadata.create_all(bind=engine)
    from database.schema import ensure_order_explanation_columns
    added_columns=ensure_order_explanation_columns(engine)
    if added_columns:
        print("Columnas de explicación agregadas a pedidos: "+", ".join(added_columns)+".")
    else:
        print("El esquema de pedidos ya estaba actualizado; no había nada que hacer.")
    from data.load_demo import load_demo
    inserted=load_demo(ROOT/"data")
    print(f"SQLite ready; six synthetic products loaded; {inserted} new synthetic sales rows.")

    try:
        from rag.service import prepare_index
        result=prepare_index()
        print(f"ChromaDB ready: {result['document']}, {result['chunks']} chunks, fingerprint {result['fingerprint'][:12]}.")
    except Exception as exc:
        print(f"RAG index not ready: {exc}",file=sys.stderr)
        if not args.allow_rag_unavailable:
            return 3
    return 0

if __name__=="__main__":
    raise SystemExit(main())
