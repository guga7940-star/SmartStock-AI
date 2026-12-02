import streamlit as st
import pandas as pd
from app.services.api import call

def show():
    st.header("Ventas")
    st.caption("Carga ventas desde un archivo CSV; los productos deben existir previamente en el catálogo.")
    uploaded=st.file_uploader("Archivo de ventas (CSV)",type=["csv"],help="Columnas requeridas: fecha (AAAA-MM-DD), producto_id, cantidad, precio_unitario y promocion (true/false). Usa una fila por venta.")
    if uploaded and st.button("Importar ventas"):
        result=call("POST","/sales/upload",files={"file":(uploaded.name,uploaded.getvalue(),"text/csv")})
        if result: st.success(f"{result['inserted']} ventas importadas; {result['already_present']} ya estaban registradas.")
    products=call("GET","/products") or []
    product_names={p["id"]:p["name"] for p in products}
    choices=["Todos"]+list(product_names)
    pid=st.selectbox("Filtrar ventas por producto",choices,format_func=lambda value:"Todos los productos" if value=="Todos" else f"{value} · {product_names[value]}",key="sales_filter_product",help="Elige un producto para ver solo sus ventas.")
    rows=call("GET","/sales",params={"product_id":pid} if pid!="Todos" else {})
    if rows:
        labels={"date":"Fecha","product_id":"Código de producto","quantity":"Unidades","unit_price":"Precio unitario (MXN)","promotion":"Promoción"}
        st.dataframe(pd.DataFrame(rows).rename(columns=labels),use_container_width=True,hide_index=True)
    else:
        st.info("No hay ventas registradas para este filtro.")
