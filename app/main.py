import streamlit as st
import pandas as pd
import plotly.express as px
from app.services.api import call
from app.views import products, sales, forecast, assistants

st.set_page_config(page_title="SmartStock AI",page_icon="📦",layout="wide")
st.markdown("""
<style>
.block-container { padding-top: 1.6rem; }
[data-testid="stMetric"] {
  background: var(--secondary-background-color);
  color: var(--text-color);
  padding: 16px;
  border-radius: 12px;
  border: 1px solid rgba(128, 128, 128, .28);
}
[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] p,
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"] {
  color: var(--text-color) !important;
}
</style>
""",unsafe_allow_html=True)
with st.sidebar:
    st.title("📦 SmartStock AI"); st.caption("Demanda e inventario para pequeños negocios")
    page=st.radio("Navegación",["Dashboard","Productos","Inventario","Historial de movimientos","Ventas","Predicción de demanda","Recomendaciones de compra","Asistente IA","Consulta documental","Historial de pedidos"])
if page=="Dashboard":
    st.title("Dashboard")
    data=call("GET","/dashboard")
    if data:
        cols=st.columns(4)
        for col,label,key,fmt in zip(cols,["Productos","Ventas totales","Unidades vendidas","Valor del inventario"],["products","sales_total","units_sold","inventory_value"],["{}","${:,.2f}","{}","${:,.2f}"]): col.metric(label,fmt.format(data[key]))
        c=st.columns(2); c[0].metric("Riesgo: stock bajo",data["low_stock"]); c[1].metric("Pronósticos guardados",data["forecasts"])
        st.metric("Posible exceso",len(data["excess_inventory"]),help="Heurística: existencias por encima del stock de seguridad superan las unidades vendidas en los últimos 28 días.")
        if data["excess_inventory"]: st.dataframe(pd.DataFrame(data["excess_inventory"]),use_container_width=True,hide_index=True)
        a,b=st.columns(2)
        if data["weekly_sales"]: a.plotly_chart(px.bar(pd.DataFrame(data["weekly_sales"]),x="week",y="sales",title="Ventas semanales",labels={"week":"Semana","sales":"Ventas ($)"}),use_container_width=True)
        if data["top_products"]: b.plotly_chart(px.bar(pd.DataFrame(data["top_products"]),x="product_id",y="units",title="Productos más vendidos",labels={"product_id":"Producto","units":"Unidades"}),use_container_width=True)
        if data["weekday_sales"]: st.plotly_chart(px.bar(pd.DataFrame(data["weekday_sales"]),x="weekday",y="units",title="Unidades vendidas por día de la semana",labels={"weekday":"Día","units":"Unidades"}),use_container_width=True)
        st.caption("Indicadores calculados a partir de registros guardados. Sin ventas, las gráficas no se muestran.")
elif page=="Productos": products.show()
elif page=="Ventas": sales.show()
elif page=="Predicción de demanda": forecast.show("forecast")
elif page=="Recomendaciones de compra": forecast.show("recommendation")
elif page=="Asistente IA": assistants.show()
elif page=="Consulta documental": assistants.show_documents()
elif page=="Inventario":
    st.title("Inventario"); items=call("GET","/inventory")
    if items: st.dataframe(items,use_container_width=True,hide_index=True)
    products_list=call("GET","/products") or []
    if products_list:
        p=st.selectbox("Producto para ajustar",products_list,format_func=lambda x:f"{x['id']} · {x['name']}"); qty=st.number_input("Cambio de existencias (negativo para salida)",step=1); reason=st.text_input("Motivo","Ajuste manual")
        if st.button("Registrar movimiento"):
            result=call("PUT",f"/inventory/{p['id']}",params={"quantity":qty,"reason":reason})
            if result: st.success(f"Existencias actualizadas: {result['stock']}"); st.rerun()
elif page=="Historial de movimientos":
    st.title("Historial de movimientos de inventario")
    items=call("GET","/inventory/movements")
    if items: st.dataframe(pd.DataFrame(items)[["product","date","quantity","reason","stock_after"]],use_container_width=True,hide_index=True)
    else: st.info("Todavía no hay movimientos. Los ajustes de existencias y cambios de stock desde Productos aparecerán aquí.")
elif page=="Historial de pedidos":
    st.title("Historial de pedidos"); history=call("GET","/orders/history")
    if history: st.dataframe(pd.json_normalize(history,record_path="items",meta=["id","created_at","status"]),use_container_width=True,hide_index=True)
    else: st.info("Aún no hay pedidos guardados.")
