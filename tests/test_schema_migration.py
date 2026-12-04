from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import backend.main as backend_main
from database.connection import Base
from database.models import PurchaseOrder
from database.schema import ensure_order_explanation_columns


def _memory_engine():
    return create_engine(
        "sqlite://",
        connect_args={"check_same_thread":False},
        poolclass=StaticPool,
    )


def test_legacy_order_table_is_upgraded_idempotently_and_keeps_rows():
    engine=_memory_engine()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE purchase_orders (id INTEGER PRIMARY KEY, created_at DATETIME, status VARCHAR(40))"
        )
        connection.exec_driver_sql(
            "INSERT INTO purchase_orders (id,status) VALUES (1,'Sugerido')"
        )

    assert ensure_order_explanation_columns(engine)==("explanation","explanation_provider")
    assert ensure_order_explanation_columns(engine)==()

    with Session(engine) as session:
        order=session.get(PurchaseOrder,1)
        assert order is not None
        assert order.status=="Sugerido"
        assert order.explanation is None
        assert order.explanation_provider is None
    engine.dispose()


def test_current_order_table_is_unchanged():
    engine=_memory_engine()
    Base.metadata.create_all(engine)

    assert ensure_order_explanation_columns(engine)==()
    columns=[column["name"] for column in inspect(engine).get_columns("purchase_orders")]
    assert columns.count("explanation")==1
    assert columns.count("explanation_provider")==1
    engine.dispose()


def test_api_startup_migrates_legacy_order_table(monkeypatch):
    engine=_memory_engine()
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE purchase_orders (id INTEGER PRIMARY KEY, created_at DATETIME, status VARCHAR(40))"
        )
    monkeypatch.setattr(backend_main,"engine",engine)

    with TestClient(backend_main.app) as client:
        assert client.get("/health").status_code==200

    columns=[column["name"] for column in inspect(engine).get_columns("purchase_orders")]
    assert "explanation" in columns
    assert "explanation_provider" in columns
    engine.dispose()
