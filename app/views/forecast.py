import streamlit as st
import pandas as pd
import plotly.express as px
from app.services.api import call

def show(mode="forecast"):
    st.header("Predicción de demanda" if mode=="forecast" else "Recomendación de compra")
    products=call("GET","/products") or []
    if not products: st.info("Registra productos e importa al menos 12 semanas de ventas antes de predecir."); return
    products_by_id={item["id"]:item for item in products}
    product_id=st.selectbox("Producto",list(products_by_id),format_func=lambda pid:f"{pid} · {products_by_id[pid]['name']}",key="selected_product_id",help="La misma selección se conserva entre Predicción y Recomendación.")
    p=products_by_id[product_id]
    if mode=="forecast" and st.button("Entrenar, evaluar y pronosticar la siguiente semana",type="primary"):
        result=call("POST","/forecast",json={"product_id":p["id"]})
        if result:
            st.session_state.last_forecast=result
            st.session_state.pop("recommendation",None)
            st.session_state.pop("order_explanation",None)
            st.session_state.pop("save_order_explanation",None)
            st.success(f"Demanda estimada para {result['target_week']}: {result['demand']} unidades ({result['model']}).")
    result=st.session_state.get("last_forecast")
    if result and result["product_id"]==p["id"] and mode=="forecast":
        a,b,c=st.columns(3); a.metric("Modelo elegido",result["model"]); b.metric("MAE",f"{result['mae']:.2f}"); c.metric("MAE línea base",f"{result['baseline_mae']:.2f}")
        pct="No calculable (sin semanas con demanda positiva)" if result["mape_nonzero_pct"] is None else f"{result['mape_nonzero_pct']:.1f}%"
        st.caption(f"RMSE: {result['rmse']:.2f} · Error porcentual absoluto medio en semanas con demanda positiva: {pct}; semanas con demanda cero excluidas: {result['zero_actual_weeks']}. {result['test_weeks']} semanas de prueba temporal.")
        table=pd.DataFrame([{"Modelo":k,"MAE":v["mae"],"RMSE":v["rmse"],"Error % (real > 0)":v["mape_nonzero_pct"]} for k,v in result["models"].items()]+[{"Modelo":"Línea base (semana anterior)","MAE":result["baseline_mae"],"RMSE":result["baseline_rmse"],"Error % (real > 0)":result["baseline_mape_nonzero_pct"]}])
        st.dataframe(table,use_container_width=True,hide_index=True)
        comparison=pd.DataFrame(result["test_comparison"]).melt(id_vars="week",var_name="Serie",value_name="Unidades")
        st.plotly_chart(px.line(comparison,x="week",y="Unidades",color="Serie",markers=True,title="Prueba temporal: ventas reales, modelos y línea base"),use_container_width=True)
        if result["history"]:
            hist=pd.DataFrame(result["history"]); hist["date"]=pd.to_datetime(hist.date)
            st.plotly_chart(px.line(hist,x="date",y="quantity",title="Ventas históricas del producto",labels={"date":"Fecha","quantity":"Unidades"}),use_container_width=True)
    if mode=="recommendation":
        if not result or result.get("product_id")!=p["id"]:
            st.info("Genera primero el pronóstico de este producto en la sección Predicción de demanda.")
            return
        st.caption("Producto al que se aplicará el pronóstico. Usa el mismo producto para el que generaste la predicción.")
        coverage=st.number_input("Días de cobertura",min_value=1,max_value=90,value=7,help="Días de demanda que quieres cubrir con el inventario disponible.")
        st.caption("¿Por cuántos días quieres tener producto disponible? 7 significa una semana. Si el proveedor tarda más, el cálculo usa el plazo de entrega mayor.")
        pending=st.number_input("Pedidos pendientes (unidades)",min_value=0,step=1,help="Unidades de este producto ya pedidas al proveedor y que todavía no recibes.")
        st.caption("Escribe las unidades que ya pediste y aún no llegan; por ejemplo, 5 si hay cinco en camino. Pon 0 si no tienes pedidos pendientes. No incluyas las existencias actuales.")
        if st.button("Calcular recomendación"):
            recommendation=call("POST","/inventory/recommendation",json={"product_id":p["id"],"forecast_units":result["demand"],"coverage_days":coverage,"pending_units":pending})
            if recommendation:
                st.session_state.recommendation=recommendation
                st.session_state.pop("order_explanation",None)
                st.session_state.pop("save_order_explanation",None)
        rec=st.session_state.get("recommendation")
        if (
            rec
            and rec["product_id"]==p["id"]
            and rec["coverage_days"]==coverage
            and rec["pending_units"]==pending
        ):
            recommendation_key=(
                p["id"],
                result["target_week"],
                result["demand"],
                rec["suggested_quantity"],
                rec["coverage_days"],
                rec["pending_units"],
            )
            left,right=st.columns(2)
            left.metric("Cantidad sugerida",f"{rec['suggested_quantity']} unidades")
            right.metric("Demanda durante cobertura",f"{rec['demand_during_coverage']:.2f} unidades",help=f"Cobertura aplicada: {rec['coverage_days']} días; toma el mayor entre cobertura y tiempo de entrega.")
            st.markdown("#### Componentes del cálculo")
            st.dataframe(pd.DataFrame([
                {"Componente":"Demanda durante cobertura","Unidades":rec["demand_during_coverage"]},
                {"Componente":"Stock de seguridad","Unidades":rec["safety_stock"]},
                {"Componente":"Existencias actuales","Unidades":-rec["available_stock"]},
                {"Componente":"Pedidos pendientes","Unidades":-rec["pending_units"]},
            ]),hide_index=True,use_container_width=True)
            st.info(rec["justification"])
            scenario={
                "product_id":p["id"],
                "product_name":p["name"],
                "forecast_units":result["demand"],
                "target_week":str(result["target_week"]),
                "coverage_days":rec["coverage_days"],
                "demand_during_coverage":rec["demand_during_coverage"],
                "safety_stock":rec["safety_stock"],
                "available_stock":rec["available_stock"],
                "pending_units":rec["pending_units"],
                "suggested_quantity":rec["suggested_quantity"],
                "calculation_justification":rec["justification"],
            }
            groq_col,ollama_col=st.columns(2)
            if groq_col.button("Consultar Groq",key=f"order_groq_{p['id']}"):
                st.session_state.pop("order_explanation",None)
                explanation_response=call("POST","/assistant/online",json={"scenario":scenario})
                if explanation_response is not None:
                    text=explanation_response.get("answer") if isinstance(explanation_response,dict) else None
                    if isinstance(text,str) and text.strip():
                        st.session_state.order_explanation={
                            "text":text.strip(),
                            "provider":"groq",
                            "recommendation_key":recommendation_key,
                        }
                        st.session_state.save_order_explanation=True
                    else:
                        st.error("El proveedor no devolvió una explicación válida; el pedido puede guardarse sin ella.")
            if ollama_col.button("Consultar Ollama",key=f"order_ollama_{p['id']}"):
                st.session_state.pop("order_explanation",None)
                explanation_response=call("POST","/assistant/local",json={"scenario":scenario})
                if explanation_response is not None:
                    text=explanation_response.get("answer") if isinstance(explanation_response,dict) else None
                    if isinstance(text,str) and text.strip():
                        st.session_state.order_explanation={
                            "text":text.strip(),
                            "provider":"ollama",
                            "recommendation_key":recommendation_key,
                        }
                        st.session_state.save_order_explanation=True
                    else:
                        st.error("El proveedor no devolvió una explicación válida; el pedido puede guardarse sin ella.")
            explanation=st.session_state.get("order_explanation")
            save_explanation=False
            if explanation and explanation["recommendation_key"]==recommendation_key:
                provider_label="Groq en línea" if explanation["provider"]=="groq" else "Ollama local"
                st.markdown(f"#### Explicación del pedido · {provider_label}")
                st.text(explanation["text"])
                save_explanation=st.checkbox(
                    "Guardar esta explicación junto al pedido",
                    value=True,
                    key="save_order_explanation",
                )
            if st.button("Guardar pedido sugerido") and rec["suggested_quantity"]>0:
                order_payload={"items":[{"product_id":p["id"],"quantity":rec["suggested_quantity"]}]}
                if save_explanation and explanation:
                    order_payload["explanation"]=explanation["text"]
                    order_payload["explanation_provider"]=explanation["provider"]
                if call("POST","/orders",json=order_payload):
                    st.success(f"Pedido guardado: {rec['suggested_quantity']} unidades de {p['name']} ({p['id']}).")
        elif rec and rec["product_id"]==p["id"]:
            st.info("Cambió la cobertura o los pedidos pendientes. Calcula de nuevo para actualizar la recomendación.")
