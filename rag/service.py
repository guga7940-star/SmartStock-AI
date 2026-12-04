import hashlib
import os
import re
from pathlib import Path

COLLECTION_NAME = "smartstock_manual"
CHUNK_SIZE = 700
CHUNK_OVERLAP = 100
INDEX_VERSION = "2"
_runtime_index = None

def fingerprint(pdf_bytes: bytes, embedding_model: str) -> str:
    digest=hashlib.sha256()
    digest.update(pdf_bytes)
    digest.update(embedding_model.encode("utf-8"))
    digest.update(f"{CHUNK_SIZE}:{CHUNK_OVERLAP}".encode("ascii"))
    digest.update(INDEX_VERSION.encode("ascii"))
    return digest.hexdigest()

def index_metadata(collection):
    return (collection.metadata or {}).get("source_fingerprint")

def collection_needs_rebuild(collection, expected_fingerprint: str) -> bool:
    return collection is None or collection.count() == 0 or index_metadata(collection) != expected_fingerprint

def _dependencies():
    try:
        import pymupdf as fitz
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        import chromadb
        from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
    except ImportError as exc:
        raise RuntimeError("Instala las dependencias RAG declaradas en requirements.txt.") from exc
    return fitz, RecursiveCharacterTextSplitter, chromadb, SentenceTransformerEmbeddingFunction

def _sections_in_text(text: str, current_section: str):
    sections=[]
    section=current_section
    lines=[]
    for line in text.splitlines():
        stripped=line.strip()
        numbered_heading=re.match(r"^\d+\.\s+(.+)$",stripped)
        if stripped.startswith("## ") or numbered_heading:
            if lines:
                sections.append((section,"\n".join(lines)))
            section=(stripped[3:].strip() if stripped.startswith("## ")
                     else numbered_heading.group(1).strip())
            lines=[line]
        else:
            lines.append(line)
    if lines:
        sections.append((section,"\n".join(lines)))
    return sections,section

def _open_index():
    global _runtime_index
    pdf=Path(os.getenv("RAG_PDF_PATH","data/manual_politicas_demo.pdf"))
    if not pdf.exists():
        raise RuntimeError(f"No se encontró el PDF configurado: {pdf}")
    pdf_bytes=pdf.read_bytes()
    embedding_model=os.getenv("RAG_EMBEDDING_MODEL","sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    current_fingerprint=fingerprint(pdf_bytes,embedding_model)
    cache_key=(str(pdf.resolve()),current_fingerprint,os.getenv("RAG_CHROMA_PATH","data/chroma"))
    if _runtime_index and _runtime_index["cache_key"]==cache_key:
        return _runtime_index

    fitz, splitter_class, chromadb, embedding_class=_dependencies()
    try:
        with fitz.open(pdf) as document:
            pages=[{"page":number+1,"text":page.get_text()} for number,page in enumerate(document)]
    except Exception as exc:
        raise RuntimeError(f"No se pudo leer el PDF configurado: {exc}") from exc
    splitter=splitter_class(chunk_size=CHUNK_SIZE,chunk_overlap=CHUNK_OVERLAP)
    chunks=[]
    section="Introducción"
    for page in pages:
        page_chunk_number=0
        page_sections,section=_sections_in_text(page["text"],section)
        for page_section,section_text in page_sections:
            for chunk in splitter.split_text(section_text):
                chunks.append((
                    f"p{page['page']}-c{page_chunk_number}",
                    chunk,
                    {"page":page["page"],"section":page_section},
                ))
                page_chunk_number+=1
    if not chunks:
        raise RuntimeError("El PDF no contiene texto extraíble para indexar.")

    try:
        client=chromadb.PersistentClient(path=os.getenv("RAG_CHROMA_PATH","data/chroma"))
        embed=embedding_class(model_name=embedding_model)
        names={collection.name for collection in client.list_collections()}
        collection=client.get_collection(COLLECTION_NAME) if COLLECTION_NAME in names else None
        if collection is not None and collection_needs_rebuild(collection,current_fingerprint):
            client.delete_collection(COLLECTION_NAME)
            collection=None
        if collection is None:
            collection=client.create_collection(
                COLLECTION_NAME,
                embedding_function=embed,
                metadata={"source_fingerprint":current_fingerprint,"source_name":pdf.name,"embedding_model":embedding_model},
            )
            collection.add(ids=[chunk[0] for chunk in chunks],documents=[chunk[1] for chunk in chunks],metadatas=[chunk[2] for chunk in chunks])
        else:
            collection=client.get_collection(COLLECTION_NAME,embedding_function=embed)
    except Exception as exc:
        raise RuntimeError(f"No se pudo generar embeddings o inicializar ChromaDB: {exc}") from exc

    _runtime_index={"cache_key":cache_key,"collection":collection,"document":pdf.name,
                    "fingerprint":current_fingerprint,"chunk_count":collection.count()}
    return _runtime_index

def prepare_index():
    pdf=Path(os.getenv("RAG_PDF_PATH","data/manual_politicas_demo.pdf"))
    embedding_model=os.getenv("RAG_EMBEDDING_MODEL","sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    if pdf.exists():
        expected=fingerprint(pdf.read_bytes(),embedding_model)
        try:
            _,_,chromadb,_=_dependencies()
            client=chromadb.PersistentClient(path=os.getenv("RAG_CHROMA_PATH","data/chroma"))
            names={collection.name for collection in client.list_collections()}
            if COLLECTION_NAME in names:
                collection=client.get_collection(COLLECTION_NAME)
                if not collection_needs_rebuild(collection,expected):
                    return {"status":"ready","document":pdf.name,"chunks":collection.count(),"fingerprint":expected}
        except Exception:
            pass
    index=_open_index()
    return {"status":"ready","document":index["document"],"chunks":index["chunk_count"],"fingerprint":index["fingerprint"]}

def ask(question: str):
    index=_open_index()
    try:
        result=index["collection"].query(query_texts=[question],n_results=min(4,index["chunk_count"]))
    except Exception as exc:
        raise RuntimeError(f"No se pudieron recuperar fragmentos desde ChromaDB: {exc}") from exc
    sources=[{"document":index["document"],**metadata,"excerpt":excerpt}
             for metadata,excerpt in zip(result["metadatas"][0],result["documents"][0])]
    if not sources:
        return {"answer":None,"generation_error":"No se encontraron fragmentos de respaldo.","sources":[]}
    context="\n".join(f"[Página {source['page']} · {source['section']}] {source['excerpt']}" for source in sources)
    from ai.ollama_service import explain
    try:
        answer=explain({"question":question,"retrieved_context":context})
    except RuntimeError as exc:
        return {"answer":None,"generation_error":str(exc),"sources":sources}
    return {"answer":answer,"generation_error":None,"sources":sources}
