import sys
import types
from pathlib import Path
from rag import service

def test_pdf_change_rebuilds_chroma_index_and_returns_citations(monkeypatch,tmp_path):
    pdf=tmp_path/"manual.pdf"
    pdf.write_bytes(b"policy version one")
    state={"collection":None,"deleted":0,"adds":[]}

    class Page:
        def __init__(self,text): self.text=text
        def get_text(self): return self.text
    class Document:
        def __init__(self,path): self.pages=[Page(Path(path).read_text())]
        def __iter__(self): return iter(self.pages)
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def close(self): pass
    fitz=types.ModuleType("pymupdf"); fitz.open=lambda path:Document(path)

    splitters=types.ModuleType("langchain_text_splitters")
    class Splitter:
        def __init__(self,**kwargs): pass
        def split_text(self,text): return [text]
    splitters.RecursiveCharacterTextSplitter=Splitter

    class Collection:
        def __init__(self,metadata): self.metadata=metadata; self.documents=[]; self.metadatas=[]
        def count(self): return len(self.documents)
        def add(self,ids,documents,metadatas):
            self.documents=list(documents); self.metadatas=list(metadatas); state["adds"].append(list(documents))
        def query(self,query_texts,n_results):
            return {"documents":[self.documents[:n_results]],"metadatas":[self.metadatas[:n_results]]}
    class Client:
        def list_collections(self): return [types.SimpleNamespace(name="smartstock_manual")] if state["collection"] else []
        def get_collection(self,*args,**kwargs): return state["collection"]
        def delete_collection(self,name): state["deleted"]+=1; state["collection"]=None
        def create_collection(self,name,embedding_function,metadata):
            state["collection"]=Collection(metadata); return state["collection"]
    client=Client()
    chromadb=types.ModuleType("chromadb"); chromadb.PersistentClient=lambda **kwargs:client
    chromadb.__path__=[]
    utils=types.ModuleType("chromadb.utils"); utils.__path__=[]
    embedding=types.ModuleType("chromadb.utils.embedding_functions")
    embedding.SentenceTransformerEmbeddingFunction=lambda **kwargs:object()
    monkeypatch.setitem(sys.modules,"pymupdf",fitz)
    monkeypatch.setitem(sys.modules,"langchain_text_splitters",splitters)
    monkeypatch.setitem(sys.modules,"chromadb",chromadb)
    monkeypatch.setitem(sys.modules,"chromadb.utils",utils)
    monkeypatch.setitem(sys.modules,"chromadb.utils.embedding_functions",embedding)
    monkeypatch.setenv("RAG_PDF_PATH",str(pdf))
    from ai import ollama_service
    monkeypatch.setattr(ollama_service,"explain",lambda scenario:"Respuesta basada en contexto")

    first=service.ask("¿Qué dice la política?")
    assert first["answer"]=="Respuesta basada en contexto"
    assert first["sources"][0]["excerpt"]=="policy version one"
    pdf.write_bytes(b"policy version two")
    service._runtime_index=None
    second=service.ask("¿Qué cambió?")
    assert state["deleted"]==1
    assert state["adds"][-1]==["policy version two"]
    assert second["sources"][0]["document"]=="manual.pdf"
