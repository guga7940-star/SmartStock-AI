from streamlit.testing.v1 import AppTest
from app.views import products as products_view


def test_product_edit_form_uses_readable_state_and_saves_selected_product(monkeypatch):
    catalog=[{"id":"P006","name":"Frijol 1 kg","category":"Abarrotes","description":"","purchase_price":28.0,"sale_price":39.0,"stock":28,"min_stock":8,"safety_stock":7,"lead_time_days":7,"supplier":"Distribuidora Norte","perishable":False}]
    calls=[]

    def fake_call(method,path,**kwargs):
        calls.append((method,path,kwargs))
        if method=="GET" and path=="/products": return catalog
        if method=="PUT" and path=="/products/P006": return {"ok":True}
        return None

    monkeypatch.setattr(products_view,"call",fake_call)
    app=AppTest.from_string("from app.views.products import show\nshow()",default_timeout=10).run()
    assert not app.exception
    next(button for button in app.button if button.label=="Cargar datos para editar").click().run()
    assert not app.exception

    edit_name=[widget for widget in app.text_input if widget.label=="Nombre del producto"][-1]
    assert edit_name.value=="Frijol 1 kg"
    edit_name.set_value("Frijol negro 1 kg")
    next(button for button in app.button if button.label=="Guardar cambios").click().run()

    assert not app.exception
    update=next(call for call in calls if call[0]=="PUT")
    assert update[1]=="/products/P006"
    assert update[2]["json"]["name"]=="Frijol negro 1 kg"
    assert "edit_product" not in app.session_state
