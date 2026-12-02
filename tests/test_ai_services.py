import pytest
from ai import groq_service, ollama_service


def test_groq_calls_configured_chat_completions_api(monkeypatch):
    calls={}
    class Response:
        status_code=200
        def raise_for_status(self): pass
        def json(self): return {"choices":[{"message":{"content":"Explicación consultada"}}]}
    def post(url,**kwargs): calls.update(url=url,**kwargs); return Response()
    monkeypatch.setenv("GROQ_API_KEY","test-key")
    monkeypatch.setenv("GROQ_MODEL","test/model")
    monkeypatch.setattr(groq_service.requests,"post",post)
    assert groq_service.explain({"stock":4})=="Explicación consultada"
    assert calls["url"]=="https://api.groq.com/openai/v1/chat/completions"
    assert calls["headers"]["Authorization"]=="Bearer test-key"
    assert calls["json"]["model"]=="test/model"
    assert calls["json"]["messages"][-1]["content"]=='{"stock": 4}'


def test_groq_missing_key_and_empty_provider_response(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY",raising=False)
    with pytest.raises(RuntimeError,match="Falta GROQ_API_KEY"):
        groq_service.explain({})
    monkeypatch.setenv("GROQ_API_KEY","test-key")
    class EmptyResponse:
        status_code=200
        def raise_for_status(self): pass
        def json(self): return {"choices":[{"message":{"content":" "}}]}
    monkeypatch.setattr(groq_service.requests,"post",lambda *args,**kwargs:EmptyResponse())
    with pytest.raises(RuntimeError,match="respuesta vacía"):
        groq_service.explain({})


def test_groq_rate_limit_returns_free_tier_guidance(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY","test-key")
    class RateLimitedResponse:
        status_code=429
        def raise_for_status(self): raise groq_service.requests.HTTPError("429",response=self)
        @property
        def text(self): return "rate limit"
    monkeypatch.setattr(groq_service.requests,"post",lambda *args,**kwargs:RateLimitedResponse())
    with pytest.raises(RuntimeError,match="límite de uso de tu nivel gratuito"):
        groq_service.explain({})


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
