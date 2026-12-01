"""Build deterministic, explicitly synthetic sample products and 26 weeks of sales."""
import csv, math
from datetime import date, timedelta
from pathlib import Path
OUT=Path(__file__).parent
products=[("P001","Arroz 1 kg","Abarrotes",24,34,45,12,8,7,"Distribuidora Norte",False),("P002","Leche 1 L","Lácteos",20,29,30,10,5,3,"Lácteos del Valle",True),("P003","Café 250 g","Bebidas",65,89,20,6,7,7,"Tostadores Centro",False),("P004","Cuaderno profesional","Papelería",32,49,18,5,10,10,"Papeles MX",False),("P005","Refresco 600 ml","Bebidas",12,20,36,10,4,2,"Bebidas Rápidas",True),("P006","Frijol 1 kg","Abarrotes",28,39,28,8,7,7,"Distribuidora Norte",False)]
with (OUT/"products_demo.csv").open("w",newline="",encoding="utf-8") as f:
 w=csv.writer(f,lineterminator="\n"); w.writerow(["id","name","category","purchase_price","sale_price","stock","min_stock","safety_stock","lead_time_days","supplier","perishable"])
 for p in products: w.writerow(p)
start=date.today()-timedelta(weeks=26)
with (OUT/"sales_demo.csv").open("w",newline="",encoding="utf-8") as f:
 w=csv.writer(f,lineterminator="\n"); w.writerow(["fecha","producto_id","cantidad","precio_unitario","promocion"])
 for day in range(182):
  d=start+timedelta(days=day); weekday=d.weekday()
  for idx,p in enumerate(products):
   base=[7,6,2,1,5,4][idx]; weekly=1.25 if weekday in (4,5) else .8 if weekday==0 else 1
   season=1+.15*math.sin(day/26+idx)
   qty=max(0,round(base*weekly*season)); promo=(day%31==idx)
   if promo: qty=round(qty*1.4)
   if qty: w.writerow([d.isoformat(),p[0],qty,p[4],str(promo).lower()])
