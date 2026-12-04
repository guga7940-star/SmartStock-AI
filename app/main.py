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
        if data["excess_inventory"]:
            labels={"product_id":"Código","name":"Producto","stock":"Existencias","recent_28_day_units":"Ventas últimos 28 días (unidades)","units_above_safety":"Unidades por encima de seguridad"}
            st.dataframe(pd.DataFrame(data["excess_inventory"]).rename(columns=labels),use_container_width=True,hide_index=True)
        a,b=st.columns(2)
        if data["weekly_sales"]: a.plotly_chart(px.bar(pd.DataFrame(data["weekly_sales"]),x="week",y="sales",title="Ventas semanales",labels={"week":"Semana","sales":"Ventas ($)"}),use_container_width=True)
        if data["top_products"]: b.plotly_chart(px.bar(pd.DataFrame(data["top_products"]),x="product_name",y="units",title="Productos más vendidos",labels={"product_name":"Producto","units":"Unidades"}),use_container_width=True)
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
    if items:
        labels={"id":"Código","name":"Producto","stock":"Existencias","min_stock":"Stock mínimo","safety_stock":"Stock de seguridad","lead_time_days":"Entrega (días)","supplier":"Proveedor"}
        st.dataframe(pd.DataFrame(items).rename(columns=labels),use_container_width=True,hide_index=True)
    products_list=call("GET","/products") or []
    if products_list:
        products_by_id={item["id"]:item for item in products_list}
        product_id=st.selectbox("Producto para ajustar",list(products_by_id),format_func=lambda pid:f"{pid} · {products_by_id[pid]['name']}",key="inventory_adjust_product",help="Selecciona el producto al que corresponde el movimiento."); p=products_by_id[product_id]
        qty=st.number_input("Cambio de existencias",value=0,step=1,help="Usa una cantidad positiva para entrada o negativa para salida."); reason=st.text_input("Motivo del movimiento","Ajuste manual",placeholder="Ejemplo: recepción, merma o corrección",help="Describe brevemente por qué cambió el inventario.")
        if st.button("Registrar movimiento"):
            result=call("PUT",f"/inventory/{p['id']}",params={"quantity":qty,"reason":reason})
            if result: st.success(f"Existencias actualizadas: {result['stock']}"); st.rerun()
elif page=="Historial de movimientos":
    st.title("Historial de movimientos de inventario")
    items=call("GET","/inventory/movements")
    if items:
        labels={"product":"Producto","date":"Fecha","quantity":"Cambio (unidades)","reason":"Motivo","stock_after":"Existencias después"}
        st.dataframe(pd.DataFrame(items)[["product","date","quantity","reason","stock_after"]].rename(columns=labels),use_container_width=True,hide_index=True)
    else: st.info("Todavía no hay movimientos. Los ajustes de existencias y cambios de stock desde Productos aparecerán aquí.")
elif page=="Historial de pedidos":
    st.title("Historial de pedidos"); history=call("GET","/orders/history")
    if history:
        provider_labels={"groq":"Groq en línea","ollama":"Ollama local"}
        for order in history:
            explanation=order.get("explanation")
            provider=order.get("explanation_provider")
            if explanation and provider:
                st.markdown(f"#### Explicación del pedido #{order['id']}")
                st.caption(provider_labels.get(provider,"Proveedor desconocido"))
                st.text(explanation)
        labels={"product_id":"Código","product_name":"Producto","quantity":"Cantidad","unit_cost":"Costo unitario (MXN)","id":"Pedido","created_at":"Fecha","status":"Estado"}
        columns=["id","created_at","status","product_id","product_name","quantity","unit_cost"]
        table=pd.json_normalize(history,record_path="items",meta=["id","created_at","status"])[columns].rename(columns=labels)
        table["Fecha"]=pd.to_datetime(table["Fecha"]).dt.strftime("%d/%m/%Y %H:%M")
        st.dataframe(table,use_container_width=True,hide_index=True)
    else: st.info("Aún no hay pedidos guardados.")
