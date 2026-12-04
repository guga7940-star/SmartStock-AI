import streamlit as st
import pandas as pd
from io import BytesIO
from pathlib import Path
from app.services.api import call

def build_sales_template(products, sales=()):
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.workbook.defined_name import DefinedName

    workbook=Workbook()
    sheet=workbook.active
    sheet.title="Ventas"
    headers=["Fecha","Producto","Cantidad","Precio unitario (MXN)","Promoción (Sí/No)"]
    sheet.append(headers)
    sheet.freeze_panes="A2"
    sheet.auto_filter.ref="A1:E1"
    widths=[18,34,14,24,22]
    for index,(header,width) in enumerate(zip(headers,widths),start=1):
        cell=sheet.cell(1,index)
        cell.font=Font(bold=True,color="FFFFFF")
        cell.fill=PatternFill("solid",fgColor="245C73")
        cell.alignment=Alignment(vertical="center")
        sheet.column_dimensions[cell.column_letter].width=width
    sheet.row_dimensions[1].height=28
    sheet["A1"].comment=Comment("Fecha de venta en formato AAAA-MM-DD.","SmartStock AI")
    sheet["B1"].comment=Comment("Selecciona un producto del catálogo en la lista desplegable.","SmartStock AI")
    sheet["C1"].comment=Comment("Unidades vendidas; debe ser un entero mayor que cero.","SmartStock AI")
    sheet["D1"].comment=Comment("Precio cobrado por unidad, en pesos mexicanos.","SmartStock AI")
    sheet["E1"].comment=Comment("Elige Sí o No.","SmartStock AI")
    product_labels={product["id"]:f"{product['id']} · {product['name']}" for product in products}
    for sale in sales:
        product_id=str(sale.get("product_id",sale.get("producto_id","")))
        product_label=product_labels.get(product_id,product_id)
        sold_date=sale.get("date",sale.get("fecha"))
        quantity=sale.get("quantity",sale.get("cantidad"))
        unit_price=sale.get("unit_price",sale.get("precio_unitario"))
        promotion=sale.get("promotion",sale.get("promocion",False))
        if sold_date is None or quantity is None or unit_price is None or not product_label:
            continue
        sheet.append([str(sold_date),product_label,int(quantity),float(unit_price),"Sí" if str(promotion).strip().lower() in {"true","1","si","sí","yes"} else "No"])

    catalog=workbook.create_sheet("Productos")
    catalog.append(["Producto disponible"])
    catalog["A1"].font=Font(bold=True,color="FFFFFF")
    catalog["A1"].fill=PatternFill("solid",fgColor="245C73")
    catalog.column_dimensions["A"].width=48
    display_names=[]
    for product in products:
        display_names.append(f"{product['id']} · {product['name']}")
        catalog.append([display_names[-1]])
    if display_names:
        workbook.defined_names.add(DefinedName("ProductosDisponibles",attr_text=f"'Productos'!$A$2:$A${len(display_names)+1}"))
        product_validation=DataValidation(type="list",formula1="=ProductosDisponibles",allow_blank=True)
        product_validation.error="Selecciona un producto de la lista de Productos."
        product_validation.errorTitle="Producto no válido"
        sheet.add_data_validation(product_validation)
        product_validation.add("B2:B5000")
    promotion_validation=DataValidation(type="list",formula1='"Sí,No"',allow_blank=True)
    sheet.add_data_validation(promotion_validation)
    promotion_validation.add("E2:E5000")

    instructions=workbook.create_sheet("Instrucciones")
    instructions.append(["Cómo llenar la plantilla"])
    instructions.append(["El archivo incluye ventas de demostración. Puedes importarlas de inmediato o reemplazarlas con las tuyas."])
    instructions.append(["Agrega una fila por producto vendido en una fecha y selecciona Producto del menú."])
    instructions.append(["Escribe Fecha como AAAA-MM-DD, Cantidad como entero positivo y Precio unitario en MXN."])
    instructions.append(["En Promoción selecciona Sí o No. Deja vacías las filas que no uses."])
    instructions.append(["No cambies los encabezados. La hoja Productos contiene el catálogo disponible al descargar."])
    instructions.column_dimensions["A"].width=105
    instructions["A1"].font=Font(bold=True,size=14,color="245C73")
    for row in range(2,7): instructions.cell(row,1).alignment=Alignment(wrap_text=True,vertical="top")
    output=BytesIO()
    workbook.save(output)
    return output.getvalue()

def show():
    st.header("Ventas")
    st.caption("Carga ventas desde CSV o descarga la plantilla Excel, que incluye el catálogo actual y una lista para seleccionar productos.")
    products=call("GET","/products") or []
    if products:
        demo_path=Path(__file__).resolve().parents[2]/"data"/"sales_demo.csv"
        demo_sales=pd.read_csv(demo_path).to_dict("records") if demo_path.exists() else []
        st.download_button("Descargar Excel con ventas de demostración",data=build_sales_template(products,demo_sales),file_name="ventas_demo_smartstock.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",help="Incluye el catálogo actual y ventas de demostración para que puedas importarlas y ver el flujo completo.")
        st.caption("El Excel incluye ventas de demostración. Si ya están cargadas, el sistema las reconoce como existentes y evita duplicarlas.")
    uploaded=st.file_uploader("Archivo de ventas (CSV o Excel .xlsx)",type=["csv","xlsx"],help="En Excel usa la plantilla descargable. Para CSV, usa las columnas fecha, producto_id, cantidad, precio_unitario y promocion.")
    if uploaded and st.button("Importar ventas"):
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if uploaded.name.lower().endswith(".xlsx") else "text/csv"
        result=call("POST","/sales/upload",files={"file":(uploaded.name,uploaded.getvalue(),mime)})
        if result: st.success(f"{result['inserted']} ventas importadas; {result['already_present']} ya estaban registradas.")
    product_names={p["id"]:p["name"] for p in products}
    choices=["Todos"]+list(product_names)
    pid=st.selectbox("Filtrar ventas por producto",choices,format_func=lambda value:"Todos los productos" if value=="Todos" else product_names[value],key="sales_filter_product",help="Elige el nombre del producto para ver solo sus ventas.")
    rows=call("GET","/sales",params={"product_id":pid} if pid!="Todos" else {})
    if rows:
        labels={"date":"Fecha","product_name":"Producto","quantity":"Unidades","unit_price":"Precio unitario (MXN)","promotion":"Promoción"}
        table=pd.DataFrame(rows)[["date","product_name","quantity","unit_price","promotion"]].rename(columns=labels)
        st.dataframe(table,use_container_width=True,hide_index=True)
    else:
        st.info("No hay ventas registradas para este filtro.")
