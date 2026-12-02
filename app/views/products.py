import streamlit as st
import pandas as pd
from app.services.api import call

def show():
    st.header("Productos")
    with st.expander("Registrar producto", expanded=False):
        with st.form("new_product"):
            cols=st.columns(3)
            pid=cols[0].text_input("Código del producto",placeholder="P001",help="Código único para identificarlo, por ejemplo P001.")
            name=cols[1].text_input("Nombre del producto",placeholder="Arroz 1 kg",help="Nombre reconocible que aparecerá en las tablas y pedidos.")
            category=cols[2].text_input("Categoría", "Abarrotes",help="Grupo al que pertenece, por ejemplo Abarrotes, Bebidas o Papelería.")
            desc=st.text_input("Descripción",placeholder="Presentación, marca u otros detalles",help="Dato opcional para distinguir productos similares.")
            c=st.columns(4); cost=c[0].number_input("Precio de compra (MXN)",min_value=0.0,format="%.2f",help="Costo por unidad pagado al proveedor."); price=c[1].number_input("Precio de venta (MXN)",min_value=0.0,format="%.2f",help="Precio por unidad cobrado al cliente."); stock=c[2].number_input("Existencias actuales",min_value=0,step=1,help="Unidades disponibles ahora."); minimum=c[3].number_input("Stock mínimo",min_value=0,step=1,help="Nivel para señalar que el inventario está bajo.")
            c=st.columns(4); safety=c[0].number_input("Stock de seguridad",min_value=0,step=1,help="Unidades de reserva que se suman al cálculo de compra."); lead=c[1].number_input("Tiempo de entrega (días)",min_value=0,step=1,value=7,help="Días que tarda el proveedor en entregar."); supplier=c[2].text_input("Proveedor",placeholder="Nombre del proveedor",help="Empresa o persona a quien se compra."); perishable=c[3].checkbox("Producto perecedero",help="Activa esta opción para alimentos u otros productos con caducidad.")
            if st.form_submit_button("Guardar producto"):
                result=call("POST","/products",json={"id":pid,"name":name,"category":category,"description":desc,"purchase_price":cost,"sale_price":price,"stock":stock,"min_stock":minimum,"safety_stock":safety,"lead_time_days":lead,"supplier":supplier,"perishable":perishable})
                if result: st.success("Producto guardado."); st.rerun()
    rows=call("GET","/products")
    products_by_id={item["id"]:item for item in rows or []}
    if products_by_id:
        labels={"id":"Código","name":"Producto","category":"Categoría","description":"Descripción","purchase_price":"Precio de compra (MXN)","sale_price":"Precio de venta (MXN)","stock":"Existencias","min_stock":"Stock mínimo","safety_stock":"Stock de seguridad","lead_time_days":"Entrega (días)","supplier":"Proveedor","perishable":"Perecedero"}
        st.dataframe(pd.DataFrame(rows).rename(columns=labels),use_container_width=True,hide_index=True)
    st.subheader("Editar o eliminar")
    if products_by_id:
        selected_id=st.selectbox("Producto",list(products_by_id),format_func=lambda pid:f"{pid} · {products_by_id[pid]['name']}",key="products_selected_id",help="Selecciona el producto que quieres modificar o eliminar.")
        chosen=products_by_id[selected_id]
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
        p=dict(st.session_state.edit_product)
        st.markdown(f"#### Editando {p['name']} · {p['id']}")
        with st.form("edit_product_form"):
            name=st.text_input("Nombre del producto",value=p["name"],key=f"edit_name_{p['id']}",help="Nombre que aparecerá en el inventario y el historial.")
            c=st.columns(3)
            stock=c[0].number_input("Existencias actuales",min_value=0,value=p["stock"],step=1,key=f"edit_stock_{p['id']}",help="Unidades disponibles ahora.")
            minimum=c[1].number_input("Stock mínimo",min_value=0,value=p["min_stock"],step=1,key=f"edit_min_{p['id']}",help="Nivel para señalar inventario bajo.")
            safety=c[2].number_input("Stock de seguridad",min_value=0,value=p["safety_stock"],step=1,key=f"edit_safety_{p['id']}",help="Unidades de reserva consideradas al calcular compras.")
            if st.form_submit_button("Guardar cambios"):
                updated={**p,"name":name,"stock":stock,"min_stock":minimum,"safety_stock":safety}
                if call("PUT",f"/products/{p['id']}",json=updated): st.session_state.pop("edit_product",None); st.rerun()
