import streamlit as st
from app.services.api import call

def show():
    st.header("Asistentes IA")
    st.caption("Hugging Face y Ollama generan explicaciones sobre datos ya calculados; sus respuestas no determinan cantidades de compra.")
    scenario=st.text_area("Escenario a explicar (JSON)",value='{"producto":"Producto demo","demanda_pronosticada":52,"existencias":12,"stock_seguridad":10,"pedido_sugerido":50,"riesgo":"alto"}')
    import json
    try: data=json.loads(scenario)
    except json.JSONDecodeError: st.error("El escenario debe ser JSON válido."); return
    left,right=st.columns(2)
    with left:
        if st.button("Consultar Hugging Face"):
            answer=call("POST","/assistant/online",json={"scenario":data})
            if answer: st.write(answer["answer"])
    with right:
        if st.button("Consultar Ollama / Qwen"):
            answer=call("POST","/assistant/local",json={"scenario":data})
            if answer: st.write(answer["answer"])
def show_documents():
    st.header("Consulta documental")
    st.caption("La respuesta se genera con Qwen usando fragmentos recuperados del PDF. Las fuentes se muestran para verificación directa.")
    question=st.text_input("Pregunta sobre las políticas del manual")
    if st.button("Buscar en el manual") and question:
        result=call("POST","/documents/ask",json={"question":question})
        if result:
            if result.get("answer"):
                st.success("Respuesta generada con el contexto recuperado.")
                st.write(result["answer"])
            else:
                st.warning(f"Se recuperaron fuentes, pero no se generó una respuesta: {result.get('generation_error','error no especificado')}")
            for source in result["sources"]:
                with st.expander(f"{source['document']} · página {source['page']} · {source['section']}"): st.write(source["excerpt"])
