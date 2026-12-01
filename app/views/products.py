import streamlit as st
from app.services.api import call

def show():
    st.header("Productos")
    with st.expander("Registrar producto", expanded=False):
        with st.form("new_product"):
            cols=st.columns(3)
            pid=cols[0].text_input("Identificador")
            name=cols[1].text_input("Nombre")
            category=cols[2].text_input("Categoría", "Abarrotes")
            desc=st.text_input("Descripción")
            c=st.columns(4); cost=c[0].number_input("Precio de compra",min_value=0.0); price=c[1].number_input("Precio de venta",min_value=0.0); stock=c[2].number_input("Existencias",min_value=0,step=1); minimum=c[3].number_input("Stock mínimo",min_value=0,step=1)
            c=st.columns(4); safety=c[0].number_input("Stock de seguridad",min_value=0,step=1); lead=c[1].number_input("Entrega (días)",min_value=0,step=1,value=7); supplier=c[2].text_input("Proveedor"); perishable=c[3].checkbox("Perecedero")
            if st.form_submit_button("Guardar producto"):
                result=call("POST","/products",json={"id":pid,"name":name,"category":category,"description":desc,"purchase_price":cost,"sale_price":price,"stock":stock,"min_stock":minimum,"safety_stock":safety,"lead_time_days":lead,"supplier":supplier,"perishable":perishable})
                if result: st.success("Producto guardado."); st.rerun()
    rows=call("GET","/products")
    if rows: st.dataframe(rows,use_container_width=True,hide_index=True)
    st.subheader("Editar o eliminar")
    if rows:
        chosen=st.selectbox("Producto",rows,format_func=lambda p:f"{p['id']} · {p['name']}")
        left,right=st.columns(2)
        with left:
            if st.button("Cargar datos para editar"):
                st.session_state.edit_product=chosen
        with right:
            if st.button("Eliminar producto",type="secondary",help="La eliminación es definitiva"):
                if st.session_state.get("confirm_delete")==chosen["id"]:
                    if call("DELETE",f"/products/{chosen['id']}"): st.session_state.pop("confirm_delete",None); st.rerun()
                else: st.session_state.confirm_delete=chosen["id"]; st.warning("Pulsa de nuevo para confirmar la eliminación.")
    if st.session_state.get("edit_product"):
        p=st.session_state.edit_product
        with st.form("edit_product"):
            p["name"]=st.text_input("Nombre",p["name"]); p["stock"]=st.number_input("Existencias",min_value=0,value=p["stock"]); p["min_stock"]=st.number_input("Stock mínimo",min_value=0,value=p["min_stock"]); p["safety_stock"]=st.number_input("Stock de seguridad",min_value=0,value=p["safety_stock"])
            if st.form_submit_button("Guardar cambios"):
                if call("PUT",f"/products/{p['id']}",json=p): st.session_state.pop("edit_product",None); st.rerun()
