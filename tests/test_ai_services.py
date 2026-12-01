import pytest
from ai import huggingface_service, ollama_service

def test_huggingface_calls_configured_inference_client(monkeypatch):
    calls={}
    class Client:
        def __init__(self,**kwargs): calls["client"]=kwargs
        def chat_completion(self,**kwargs):
            calls["request"]=kwargs
            return type("Result",(),{"choices":[type("Choice",(),{"message":type("Message",(),{"content":"Explicación consultada"})()})()]})()
    monkeypatch.setenv("HF_TOKEN","test-token")
    monkeypatch.setenv("HF_MODEL","test/model")
    monkeypatch.setattr(huggingface_service,"InferenceClient",Client)
    assert huggingface_service.explain({"stock":4})=="Explicación consultada"
    assert calls["client"]["token"]=="test-token"
    assert calls["client"]["model"]=="test/model"
    assert calls["request"]["messages"][-1]["content"]=='{"stock": 4}'

def test_huggingface_missing_token_and_empty_provider_response(monkeypatch):
    monkeypatch.delenv("HF_TOKEN",raising=False)
    with pytest.raises(RuntimeError,match="Falta HF_TOKEN"):
        huggingface_service.explain({})
    monkeypatch.setenv("HF_TOKEN","test-token")
    class EmptyClient:
        def __init__(self,**kwargs): pass
        def chat_completion(self,**kwargs):
            return type("Result",(),{"choices":[type("Choice",(),{"message":type("Message",(),{"content":" "})()})()]})()
    monkeypatch.setattr(huggingface_service,"InferenceClient",EmptyClient)
    with pytest.raises(RuntimeError,match="respuesta vacía"):
        huggingface_service.explain({})

def test_ollama_posts_to_configured_model_and_handles_invalid_response(monkeypatch):
    calls={}
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"message":{"content":"Respuesta local"}}
    def post(url,**kwargs): calls.update(url=url,**kwargs); return Response()
    monkeypatch.setattr(ollama_service.requests,"post",post)
    monkeypatch.setenv("OLLAMA_URL","http://ollama-test:11434")
    monkeypatch.setenv("OLLAMA_MODEL","qwen-test")
    assert ollama_service.explain({"ventas":8})=="Respuesta local"
    assert calls["url"]=="http://ollama-test:11434/api/chat"
    assert calls["json"]["model"]=="qwen-test"
    class InvalidResponse(Response):
        def json(self): return {"message":{}}
    monkeypatch.setattr(ollama_service.requests,"post",lambda *args,**kwargs:InvalidResponse())
    with pytest.raises(RuntimeError,match="no está disponible"):
        ollama_service.explain({})
    def offline(*args,**kwargs): raise ollama_service.requests.ConnectionError("offline")
    monkeypatch.setattr(ollama_service.requests,"post",offline)
    with pytest.raises(RuntimeError,match="no está disponible"):
        ollama_service.explain({})
