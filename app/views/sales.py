import streamlit as st
import pandas as pd
from app.services.api import call

def show():
    st.header("Ventas")
    st.caption("Los registros de ventas se cargan desde CSV; se rechazan fechas/cantidades inválidas y productos no registrados.")
    uploaded=st.file_uploader("CSV con columnas fecha, producto_id, cantidad, precio_unitario, promocion",type=["csv"])
    if uploaded and st.button("Importar ventas"):
        result=call("POST","/sales/upload",files={"file":(uploaded.name,uploaded.getvalue(),"text/csv")})
        if result: st.success(f"{result['inserted']} ventas importadas; {result['already_present']} ya estaban registradas.")
    pid=st.text_input("Filtrar por producto (opcional)")
    rows=call("GET","/sales",params={"product_id":pid} if pid else {})
    if rows: st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
