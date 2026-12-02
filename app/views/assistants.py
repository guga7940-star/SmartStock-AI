import streamlit as st
from app.services.api import call

def show():
    st.header("Asistentes IA")
    st.caption("Groq ofrece consultas en línea con límites del nivel gratuito; Ollama / Qwen se ejecuta localmente. Las respuestas explican datos ya calculados y no determinan cantidades de compra.")
    scenario=st.text_area("Escenario a explicar (JSON)",value='{"producto":"Producto demo","demanda_pronosticada":52,"existencias":12,"stock_seguridad":10,"pedido_sugerido":50,"riesgo":"alto"}',height=140,help="Pega un objeto JSON con el pronóstico, existencias y pedido sugerido. El modelo explica estos datos; no calcula ni modifica la cantidad.")
    import json
    try: data=json.loads(scenario)
    except json.JSONDecodeError: st.error("El escenario debe ser JSON válido."); return
    cloud,local=st.columns(2)
    with cloud:
        st.markdown("**Groq · servicio en línea**")
        if st.button("Consultar Groq"):
            answer=call("POST","/assistant/online",json={"scenario":data})
            if answer: st.write(answer["answer"])
    with local:
        st.markdown("**Local · sin costo por consulta**")
        if st.button("Consultar Ollama / Qwen", type="primary"):
            answer=call("POST","/assistant/local",json={"scenario":data})
            if answer: st.write(answer["answer"])
def show_documents():
    st.header("Consulta documental")
    st.caption("La respuesta se genera con Qwen usando fragmentos recuperados del PDF. Las fuentes se muestran para verificación directa.")
    question=st.text_input("Pregunta sobre las políticas del manual",placeholder="Ejemplo: ¿qué stock de seguridad recomienda para perecederos?",help="Pregunta sobre el contenido del PDF cargado. La respuesta incluirá los fragmentos recuperados para que puedas comprobarla.")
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
