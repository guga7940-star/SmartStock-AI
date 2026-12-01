"""Load the explicitly synthetic CSV scenario into the local SQLite database."""
import csv
from datetime import date
from pathlib import Path
from database.connection import Base, engine, SessionLocal
from database.models import Product, Sale

def load_demo(data_dir=None):
    data_dir=Path(data_dir or Path(__file__).resolve().parent)
    Base.metadata.create_all(engine)
    db=SessionLocal()
    try:
        with (data_dir/"products_demo.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if not db.get(Product,row["id"]):
                    db.add(Product(id=row["id"],name=row["name"],category=row["category"],purchase_price=float(row["purchase_price"]),sale_price=float(row["sale_price"]),stock=int(row["stock"]),min_stock=int(row["min_stock"]),safety_stock=int(row["safety_stock"]),lead_time_days=int(row["lead_time_days"]),supplier=row["supplier"],perishable=row["perishable"].lower()=="true"))
        db.commit()
        added=0
        with (data_dir/"sales_demo.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                d=date.fromisoformat(row["fecha"]); pid=row["producto_id"]; qty=int(row["cantidad"]); price=float(row["precio_unitario"]); promo=row["promocion"]=="true"
                if not db.query(Sale).filter_by(date=d,product_id=pid,quantity=qty,unit_price=price,promotion=promo).first():
                    db.add(Sale(date=d,product_id=pid,quantity=qty,unit_price=price,promotion=promo)); added+=1
        db.commit()
        return added
    finally:
        db.close()

if __name__=="__main__":
    print(f"Loaded synthetic demo data; {load_demo()} new sales rows.")
