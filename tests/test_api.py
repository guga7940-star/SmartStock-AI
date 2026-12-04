import io
import pytest
from openpyxl import Workbook
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from database.connection import Base, get_db
from backend.main import app

engine=create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
TestingSession=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
Base.metadata.create_all(engine)

def override_db():
    db=TestingSession()
    try: yield db
    finally: db.close()

app.dependency_overrides[get_db]=override_db
client=TestClient(app)

@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
    yield

def product(product_id="x1"):
    return {"id":product_id,"name":"Producto","category":"Demo","description":"","purchase_price":2,"sale_price":3,"stock":10,"min_stock":2,"safety_stock":3,"lead_time_days":7,"supplier":"Proveedor","perishable":False}

def test_product_crud_and_validation():
    assert client.post("/products",json=product()).status_code==201
    assert client.get("/products").json()[0]["id"]=="x1"
    bad=product("bad"); bad["stock"]=-1
    assert client.post("/products",json=bad).status_code==422
    assert client.delete("/products/x1").status_code==200

def test_dashboard_top_products_uses_recognizable_product_names():
    item=product("P006"); item["name"]="Frijol 1 kg"
    assert client.post("/products",json=item).status_code==201
    csv=b"fecha,producto_id,cantidad,precio_unitario,promocion\n2026-11-01,P006,5,39,false\n"
    assert client.post("/sales/upload",files={"file":("ventas.csv",csv,"text/csv")}).status_code==200
    dashboard=client.get("/dashboard").json()
    assert dashboard["top_products"][0]["product_id"]=="P006"
    assert dashboard["top_products"][0]["product_name"]=="Frijol 1 kg"

def test_sales_upload_validates_columns_and_product_ids():
    client.post("/products",json=product())
    good=b"fecha,producto_id,cantidad,precio_unitario,promocion\n2026-01-01,x1,4,3,false\n"
    response=client.post("/sales/upload",files={"file":("sales.csv",good,"text/csv")})
    assert response.status_code==200 and response.json()["inserted"]==1
    missing=client.post("/sales/upload",files={"file":("bad.csv",b"x,y\n1,2\n","text/csv")})
    assert missing.status_code==422
    unknown=b"fecha,producto_id,cantidad,precio_unitario,promocion\n2026-01-01,missing,4,3,false\n"
    assert client.post("/sales/upload",files={"file":("sales.csv",unknown,"text/csv")}).status_code==422
    empty=client.post("/sales/upload",files={"file":("empty.csv",b"","text/csv")})
    assert empty.status_code==422
    invalid_promo=b"fecha,producto_id,cantidad,precio_unitario,promocion\n2026-01-01,x1,4,3,muchas\n"
    assert client.post("/sales/upload",files={"file":("sales.csv",invalid_promo,"text/csv")}).status_code==422

def test_sales_excel_upload_resolves_product_name_and_returns_recognizable_name():
    item=product("P006"); item["name"]="Frijol 1 kg"
    assert client.post("/products",json=item).status_code==201
    workbook=Workbook(); sheet=workbook.active; sheet.title="Ventas"
    sheet.append(["Fecha","Producto","Cantidad","Precio unitario (MXN)","Promoción (Sí/No)"])
    sheet.append(["2026-11-30","P006 · Frijol 1 kg",7,39,"No"])
    sheet.append([None,None,None,None,None])
    content=io.BytesIO(); workbook.save(content)
    response=client.post("/sales/upload",files={"file":("ventas.xlsx",content.getvalue(),"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert response.status_code==200, response.text
    row=client.get("/sales").json()[0]
    assert row["product_id"]=="P006"
    assert row["product_name"]=="Frijol 1 kg"
    assert row["quantity"]==7

def test_empty_excel_template_explains_that_a_sale_row_is_required():
    workbook=Workbook(); sheet=workbook.active; sheet.title="Ventas"
    sheet.append(["Fecha","Producto","Cantidad","Precio unitario (MXN)","Promoción (Sí/No)"])
    content=io.BytesIO(); workbook.save(content)
    response=client.post("/sales/upload",files={"file":("plantilla.xlsx",content.getvalue(),"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert response.status_code==422
    assert "agrega al menos una fila" in response.json()["detail"]

def test_inventory_rejects_negative_result_and_order_persists():
    client.post("/products",json=product())
    assert client.put("/inventory/x1",params={"quantity":-11}).status_code==422
    created=client.post("/orders",json={"items":[{"product_id":"x1","quantity":5}]})
    assert created.status_code==201
    assert client.get("/orders/history").json()[0]["items"][0]["quantity"]==5

def test_order_history_keeps_selected_product_id_and_name():
    item=product("P006"); item["name"]="Frijol 1 kg"
    assert client.post("/products",json=item).status_code==201
    created=client.post("/orders",json={"items":[{"product_id":"P006","quantity":3}]})
    assert created.status_code==201
    assert created.json()["explanation"] is None
    assert created.json()["explanation_provider"] is None
    saved=client.get("/orders/history").json()[0]["items"][0]
    assert saved["product_id"]=="P006"
    assert saved["product_name"]=="Frijol 1 kg"
    assert saved["quantity"]==3
    saved_order=client.get("/orders/history").json()[0]
    assert saved_order["explanation"] is None
    assert saved_order["explanation_provider"] is None

@pytest.mark.parametrize(
    ("path","provider","answer"),
    [
        ("/assistant/online","groq","Explicación generada por Groq."),
        ("/assistant/local","ollama","Explicación generada por Ollama."),
    ],
)
def test_order_saves_and_returns_provider_explanation(monkeypatch,path,provider,answer):
    from ai import groq_service, ollama_service
    monkeypatch.setattr(groq_service,"explain",lambda scenario:"Explicación generada por Groq.")
    monkeypatch.setattr(ollama_service,"explain",lambda scenario:"Explicación generada por Ollama.")
    assert client.post("/products",json=product()).status_code==201
    explanation_response=client.post(path,json={"scenario":{"suggested_quantity":5}})
    assert explanation_response.status_code==200
    assert explanation_response.json()["answer"]==answer
    created=client.post(
        "/orders",
        json={
            "items":[{"product_id":"x1","quantity":5}],
            "explanation":explanation_response.json()["answer"],
            "explanation_provider":provider,
        },
    )
    assert created.status_code==201
    assert created.json()["explanation"]==answer
    assert created.json()["explanation_provider"]==provider
    saved=client.get("/orders/history").json()[0]
    assert saved["explanation"]==answer
    assert saved["explanation_provider"]==provider

@pytest.mark.parametrize(
    "fields",
    [
        {"explanation":"Falta proveedor."},
        {"explanation_provider":"groq"},
        {"explanation":"Texto","explanation_provider":"desconocido"},
        {"explanation":"x"*4001,"explanation_provider":"groq"},
        {"explanation":"   ","explanation_provider":"groq"},
    ],
)
def test_order_rejects_invalid_explanation_fields(fields):
    response=client.post(
        "/orders",
        json={"items":[{"product_id":"x1","quantity":1}],**fields},
    )
    assert response.status_code==422

def test_provider_error_is_not_saved_as_order_explanation(monkeypatch):
    from ai import groq_service

    def fail(scenario):
        raise RuntimeError("Proveedor no disponible.")

    monkeypatch.setattr(groq_service,"explain",fail)
    failed=client.post("/assistant/online",json={"scenario":{"suggested_quantity":5}})
    assert failed.status_code==503
    assert client.post("/products",json=product()).status_code==201
    created=client.post("/orders",json={"items":[{"product_id":"x1","quantity":5}]})
    assert created.status_code==201
    saved=client.get("/orders/history").json()[0]
    assert saved["explanation"] is None
    assert saved["explanation_provider"] is None

def test_inventory_movements_include_date_reason_and_resulting_stock():
    client.post("/products",json=product())
    client.put("/inventory/x1",params={"quantity":5,"reason":"Recepción"})
    client.put("/inventory/x1",params={"quantity":-2,"reason":"Merma"})
    rows=client.get("/inventory/movements").json()
    assert [row["quantity"] for row in rows]==[-2,5]
    assert [row["stock_after"] for row in rows]==[13,15]
    assert rows[0]["reason"]=="Merma" and rows[0]["product"]=="Producto"

def test_recommendation_returns_auditable_components():
    client.post("/products",json=product())
    response=client.post("/inventory/recommendation",json={"product_id":"x1","forecast_units":14,"coverage_days":7,"pending_units":1})
    assert response.status_code==200
    result=response.json()
    assert result["coverage_days"]==7
    assert result["suggested_quantity"]==6
    assert "ceil(max(0," in result["justification"]
    assert client.post("/inventory/recommendation",json={"product_id":"missing","forecast_units":1}).status_code==404

def test_order_with_unknown_product_is_rejected_without_saving():
    response=client.post("/orders",json={"items":[{"product_id":"missing","quantity":2}]})
    assert response.status_code==404
    assert client.get("/orders/history").json()==[]

def test_external_routes_use_service_and_return_provider(monkeypatch):
    from ai import groq_service, ollama_service
    monkeypatch.setattr(groq_service,"explain",lambda scenario:"respuesta real mockeada")
    monkeypatch.setattr(ollama_service,"explain",lambda scenario:"respuesta local mockeada")
    assert client.post("/assistant/online",json={"scenario":{"stock":3}}).json()=={"answer":"respuesta real mockeada","provider":"Groq"}
    assert client.post("/assistant/local",json={"scenario":{"stock":3}}).json()=={"answer":"respuesta local mockeada","provider":"Ollama"}

def test_document_route_reports_missing_generation_without_faking_answer(monkeypatch):
    from rag import service
    payload={"answer":None,"generation_error":"Ollama no disponible","sources":[{"document":"manual.pdf","page":2,"section":"Stock","excerpt":"texto fuente"}]}
    monkeypatch.setattr(service,"ask",lambda question:payload)
    response=client.post("/documents/ask",json={"question":"¿Cuál es la política de stock?"})
    assert response.status_code==200
    assert response.json()["answer"] is None
    assert response.json()["generation_error"]=="Ollama no disponible"
    assert response.json()["sources"][0]["page"]==2
