import streamlit as st
from app.services.api import call

def show():
    st.header("Asistentes IA")
    st.caption("Groq ofrece consultas en línea con límites del nivel gratuito; Ollama / Qwen se ejecuta localmente. Las respuestas explican datos ya calculados y no determinan cantidades de compra.")
    scenario=st.text_area(
        "Situación a explicar",
        value="Arroz 1 kg: demanda prevista de 52 unidades, existencias de 12, stock de seguridad de 10 y pedido sugerido de 50. El riesgo de desabasto es alto.",
        height=140,
        help="Escribe en texto los datos que quieres que explique el modelo. El modelo no calcula ni modifica la cantidad sugerida.",
    ).strip()
    cloud,local=st.columns(2)
    with cloud:
        st.markdown("**Groq · servicio en línea**")
        if st.button("Consultar Groq"):
            if not scenario:
                st.error("Escribe la situación que quieres explicar.")
            else:
                answer=call("POST","/assistant/online",json={"scenario":scenario})
                if answer: st.write(answer["answer"])
    with local:
        st.markdown("**Local · sin costo por consulta**")
        if st.button("Consultar Ollama / Qwen", type="primary"):
            if not scenario:
                st.error("Escribe la situación que quieres explicar.")
            else:
                answer=call("POST","/assistant/local",json={"scenario":scenario})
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
