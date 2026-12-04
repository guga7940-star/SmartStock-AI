from pathlib import Path

from openpyxl import load_workbook


def test_sales_workbook_includes_demo_rows_and_product_names():
    path=Path(__file__).resolve().parents[1]/"plantillas"/"plantilla_ventas.xlsx"
    workbook=load_workbook(path,data_only=True)
    sales=workbook["Ventas"]
    assert sales.max_row>2
    assert sales["B2"].value.startswith("P001 · Arroz")
    assert sales["A2"].value and sales["C2"].value>0
    assert "demostración" in workbook["Instrucciones"]["A2"].value
