from sqlalchemy import Engine, inspect


def ensure_order_explanation_columns(engine: Engine) -> tuple[str, ...]:
    """Add nullable explanation fields to legacy SQLite order tables.

    Returns the names added; an empty tuple means the schema was already current.
    """
    if engine.dialect.name != "sqlite":
        raise RuntimeError("La actualización de pedidos solo está implementada para SQLite.")

    added=[]
    with engine.begin() as connection:
        inspector=inspect(connection)
        if "purchase_orders" not in inspector.get_table_names():
            raise RuntimeError("No existe la tabla purchase_orders para actualizar.")
        existing={column["name"] for column in inspector.get_columns("purchase_orders")}
        for column_name,column_type in (
            ("explanation","TEXT"),
            ("explanation_provider","VARCHAR(20)"),
        ):
            if column_name not in existing:
                connection.exec_driver_sql(
                    f"ALTER TABLE purchase_orders ADD COLUMN {column_name} {column_type}"
                )
                added.append(column_name)
    return tuple(added)
