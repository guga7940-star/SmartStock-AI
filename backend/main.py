from datetime import date, timedelta
from io import BytesIO
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import unicodedata
import pandas as pd
import numpy as np
import logging
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from dotenv import load_dotenv
load_dotenv()
from sqlalchemy.orm import Session
from sqlalchemy import desc
from sqlalchemy.exc import SQLAlchemyError
from database.connection import Base, engine, get_db
from database.schema import ensure_order_explanation_columns
from database.models import Product, Sale, InventoryMovement, Forecast, PurchaseOrder, PurchaseOrderDetail
from backend.schemas.models import ProductIn, ProductOut, ForecastIn, RecommendationIn, AssistantIn, AskIn, OrderIn
from inventory.recommendation import recommend

Base.metadata.create_all(bind=engine)
logger=logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    added_columns=ensure_order_explanation_columns(engine)
    if added_columns:
        logger.info("Columnas de explicación agregadas a pedidos: %s",", ".join(added_columns))
    else:
        logger.info("El esquema de pedidos ya estaba actualizado; no había nada que hacer.")
    yield

app = FastAPI(
    title="SmartStock AI API",
    version="1.0.0",
    description="API para demanda, inventario y reabastecimiento.",
    lifespan=lifespan,
)

@app.get("/health")
def health(): return {"status":"ok"}

@app.get("/products", response_model=list[ProductOut])
def products(db: Session = Depends(get_db)): return db.query(Product).order_by(Product.name).all()

@app.post("/products", response_model=ProductOut, status_code=201)
def create_product(body: ProductIn, db: Session = Depends(get_db)):
    if db.get(Product, body.id): raise HTTPException(409, "Ya existe un producto con ese identificador.")
    item = Product(**body.model_dump()); db.add(item); db.commit(); db.refresh(item); return item

@app.put("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: str, body: ProductIn, db: Session = Depends(get_db)):
    item = db.get(Product, product_id)
    if not item: raise HTTPException(404, "Producto no encontrado.")
    if body.id != product_id: raise HTTPException(422, "El identificador no puede cambiar.")
    previous_stock=item.stock
    for key, value in body.model_dump().items(): setattr(item, key, value)
    if item.stock != previous_stock:
        db.add(InventoryMovement(product_id=product_id,quantity_change=item.stock-previous_stock,reason="Edición de existencias"))
    db.commit(); db.refresh(item); return item

@app.delete("/products/{product_id}")
def delete_product(product_id: str, db: Session = Depends(get_db)):
    item = db.get(Product, product_id)
    if not item: raise HTTPException(404, "Producto no encontrado.")
    if db.query(Sale).filter_by(product_id=product_id).first() or db.query(Forecast).filter_by(product_id=product_id).first() or db.query(PurchaseOrderDetail).filter_by(product_id=product_id).first() or db.query(InventoryMovement).filter_by(product_id=product_id).first():
        raise HTTPException(409, "No se puede eliminar: el producto tiene historial de ventas, inventario, pronóstico o pedidos.")
    db.delete(item); db.commit(); return {"deleted": product_id}

@app.get("/inventory")
def inventory(db: Session = Depends(get_db)):
    return [{"product_id":p.id,"name":p.name,"stock":p.stock,"min_stock":p.min_stock,"safety_stock":p.safety_stock,
             "inventory_value":p.stock*p.purchase_price,"status":"Bajo" if p.stock <= p.min_stock else "Normal"} for p in db.query(Product).all()]

@app.put("/inventory/{product_id}")
def adjust_inventory(product_id: str, quantity: int, reason: str = "Ajuste", db: Session = Depends(get_db)):
    p=db.get(Product, product_id)
    if not p: raise HTTPException(404,"Producto no encontrado.")
    if p.stock+quantity < 0: raise HTTPException(422,"Las existencias no pueden ser negativas.")
    p.stock += quantity; db.add(InventoryMovement(product_id=product_id,quantity_change=quantity,reason=reason)); db.commit()
    return {"product_id":product_id,"stock":p.stock}

@app.get("/inventory/movements")
def inventory_movements(product_id: str|None=None, db: Session=Depends(get_db)):
    query=db.query(InventoryMovement)
    if product_id: query=query.filter(InventoryMovement.product_id==product_id)
    movements=query.order_by(desc(InventoryMovement.created_at),desc(InventoryMovement.id)).all()
    running={}
    result=[]
    for movement in movements:
        product=db.get(Product,movement.product_id)
        if product is None: continue
        if movement.product_id not in running: running[movement.product_id]=product.stock
        stock_after=running[movement.product_id]
        result.append({"id":movement.id,"product_id":movement.product_id,"product":product.name,"date":movement.created_at,
                       "quantity":movement.quantity_change,"reason":movement.reason,"stock_after":stock_after})
        running[movement.product_id]-=movement.quantity_change
    return result

@app.post("/sales/upload")
async def upload_sales(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        raw = await file.read()
        if not raw: raise ValueError("El archivo está vacío.")
        suffix=(file.filename or "").lower().rsplit(".",1)[-1]
        if suffix=="xlsx":
            try: df=pd.read_excel(BytesIO(raw),engine="openpyxl")
            except Exception as exc: raise ValueError("No se pudo leer el Excel. Usa una plantilla .xlsx válida con la hoja Ventas.") from exc
        elif suffix=="csv":
            df=pd.read_csv(BytesIO(raw))
        else:
            raise ValueError("Formato no admitido. Carga un archivo CSV o Excel .xlsx.")
        df=df.dropna(how="all")
        if df.empty:
            raise ValueError("La plantilla no contiene ventas. En la hoja Ventas agrega al menos una fila con fecha, producto, cantidad, precio y promoción antes de importarla.")
        def normalize_column(value):
            value=unicodedata.normalize("NFKD",str(value)).encode("ascii","ignore").decode("ascii").lower().strip()
            return "_".join(value.replace("("," ").replace(")"," ").replace("/"," ").split())
        aliases={"producto":"product_name","nombre_producto":"product_name","producto_nombre":"product_name",
                 "producto_id":"producto_id","codigo_producto":"producto_id","codigo_de_producto":"producto_id","fecha":"fecha","cantidad":"cantidad",
                 "unidades":"cantidad","precio_unitario":"precio_unitario","precio_unitario_mxn":"precio_unitario",
                 "promocion":"promocion","promocion_si_no":"promocion"}
        df=df.rename(columns={column:aliases[normalize_column(column)] for column in df.columns if normalize_column(column) in aliases})
        if "producto_id" not in df.columns:
            if "product_name" not in df.columns: raise ValueError("Incluye la columna Producto o Código de producto.")
            products=db.query(Product).all()
            by_name={}
            by_id={product.id for product in products}
            for product in products:
                key=normalize_column(product.name)
                by_name.setdefault(key,[]).append(product.id)
            resolved=[]; invalid=[]; ambiguous=[]
            for name in df["product_name"].fillna("").astype(str):
                candidate=name.strip()
                displayed_id=candidate.split(" · ",1)[0].strip()
                matches=[displayed_id] if displayed_id in by_id else by_name.get(normalize_column(candidate),[])
                if len(matches)==1: resolved.append(matches[0])
                else:
                    resolved.append(None)
                    (ambiguous if len(matches)>1 else invalid).append(name)
            if ambiguous: raise ValueError(f"Hay nombres de producto repetidos en el catálogo; usa Código de producto para: {', '.join(sorted(set(ambiguous)))}")
            if invalid: raise ValueError(f"Productos no encontrados en el catálogo: {', '.join(sorted(set(invalid)))}")
            df["producto_id"]=resolved
        required={"fecha","producto_id","cantidad","precio_unitario","promocion"}
        if not required.issubset(df.columns): raise ValueError(f"Faltan columnas: {', '.join(sorted(required-set(df.columns)))}")
        df=df[["fecha","producto_id","cantidad","precio_unitario","promocion"]].copy()
        if df.empty: raise ValueError("El archivo no contiene registros de ventas.")
        promo_values=df.promocion.astype(str).str.strip().str.lower()
        if not promo_values.isin(["true","false","1","0","si","sí","no","yes","no"]).all(): raise ValueError("La columna promocion debe contener valores booleanos.")
        df["fecha"]=pd.to_datetime(df.fecha, errors="coerce").dt.date
        df["cantidad"]=pd.to_numeric(df.cantidad,errors="coerce"); df["precio_unitario"]=pd.to_numeric(df.precio_unitario,errors="coerce")
        df["promocion"]=promo_values.isin(["true","1","si","sí","yes"])
        if df.fecha.isna().any() or df.cantidad.isna().any() or df.precio_unitario.isna().any(): raise ValueError("Hay fechas o valores numéricos inválidos.")
        if not (df.cantidad % 1 == 0).all() or not np.isfinite(df[["cantidad","precio_unitario"]].to_numpy()).all(): raise ValueError("Cantidad y precio deben ser números finitos; cantidad debe ser entera.")
        if (df.cantidad<=0).any() or (df.precio_unitario<0).any(): raise ValueError("Cantidad debe ser positiva y precio no negativo.")
        if df.duplicated().any(): raise ValueError("El CSV contiene registros duplicados.")
        ids=set(df.producto_id.astype(str)); known={p.id for p in db.query(Product).filter(Product.id.in_(ids)).all()}
        if ids-known: raise ValueError(f"Productos inexistentes: {', '.join(sorted(ids-known))}")
        inserted=0; skipped=0
        for row in df.itertuples(index=False):
            exists=db.query(Sale).filter_by(date=row.fecha,product_id=str(row.producto_id),quantity=int(row.cantidad),unit_price=float(row.precio_unitario),promotion=bool(row.promocion)).first()
            if exists: skipped+=1; continue
            db.add(Sale(date=row.fecha,product_id=str(row.producto_id),quantity=int(row.cantidad),unit_price=float(row.precio_unitario),promotion=bool(row.promocion))); inserted+=1
        db.commit(); return {"inserted":inserted,"already_present":skipped,"valid_rows":len(df)}
    except (ValueError, UnicodeDecodeError, pd.errors.ParserError) as exc:
        db.rollback()
        raise HTTPException(422, str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        raise HTTPException(500,"No fue posible guardar las ventas por un error de base de datos.") from exc

@app.get("/sales")
def sales(product_id: str|None=None, db: Session=Depends(get_db)):
    q=db.query(Sale,Product.name).join(Product,Sale.product_id==Product.id)
    if product_id: q=q.filter(Sale.product_id==product_id)
    return [{"date":sale.date,"product_id":sale.product_id,"product_name":name,"quantity":sale.quantity,"unit_price":sale.unit_price,"promotion":sale.promotion} for sale,name in q.order_by(Sale.date).all()]

@app.get("/dashboard")
def dashboard(db: Session=Depends(get_db)):
    prods=db.query(Product).all(); sales=db.query(Sale).all()
    by_week={}
    for s in sales:
        monday=s.date-timedelta(days=s.date.weekday()); by_week[monday.isoformat()]=by_week.get(monday.isoformat(),0)+s.quantity*s.unit_price
    top={}
    for s in sales: top[s.product_id]=top.get(s.product_id,0)+s.quantity
    product_names={p.id:p.name for p in prods}
    weekdays={name:0 for name in ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"]}
    for s in sales: weekdays[list(weekdays)[s.date.weekday()]]+=s.quantity
    cutoff=date.today()-timedelta(days=28)
    recent={}
    for s in sales:
        if s.date>=cutoff: recent[s.product_id]=recent.get(s.product_id,0)+s.quantity
    excess=[{"product_id":p.id,"name":p.name,"stock":p.stock,"recent_28_day_units":recent.get(p.id,0),"units_above_safety":max(0,p.stock-p.safety_stock)}
            for p in prods if p.stock-p.safety_stock>recent.get(p.id,0)]
    return {"products":len(prods),"sales_total":round(sum(s.quantity*s.unit_price for s in sales),2),"units_sold":sum(s.quantity for s in sales),
            "inventory_value":round(sum(p.stock*p.purchase_price for p in prods),2),"low_stock":sum(p.stock<=p.min_stock for p in prods),
            "excess_inventory":excess,
            "forecasts":db.query(Forecast).count(),"weekly_sales":[{"week":k,"sales":v} for k,v in sorted(by_week.items())],
            "top_products":[{"product_id":k,"product_name":product_names.get(k,k),"units":v} for k,v in sorted(top.items(),key=lambda x:x[1],reverse=True)[:10]],
            "weekday_sales":[{"weekday":k,"units":v} for k,v in weekdays.items()]}

@app.post("/forecast")
def forecast(body: ForecastIn, db: Session=Depends(get_db)):
    p=db.get(Product,body.product_id)
    if not p: raise HTTPException(404,"Producto no encontrado.")
    rows=db.query(Sale).filter_by(product_id=p.id).order_by(Sale.date).all()
    if not rows: raise HTTPException(422,"Este producto no tiene ventas históricas.")
    from ml.train import fit_evaluate
    frame=pd.DataFrame([{"date":s.date,"quantity":s.quantity,"promotion":s.promotion} for s in rows])
    from ml.predict import model_path
    try: result=fit_evaluate(frame,model_dir=str(model_path(p.id).parent))
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc
    target=date.today()+timedelta(days=7-date.today().weekday())
    db.add(Forecast(product_id=p.id,target_week=target,demand=result["demand"],model_name=result["model"],mae=result["mae"],rmse=result["rmse"],baseline_mae=result["baseline_mae"])); db.commit()
    result.update({"product_id":p.id,"product_name":p.name,"target_week":target,"history":[{"date":s.date,"quantity":s.quantity} for s in rows]})
    return result

@app.get("/models/{product_id}")
def saved_model(product_id: str, db: Session=Depends(get_db)):
    if not db.get(Product,product_id): raise HTTPException(404,"Producto no encontrado.")
    from ml.predict import load_model
    try: artifact=load_model(product_id)
    except FileNotFoundError as exc: raise HTTPException(404,str(exc)) from exc
    return {"product_id":product_id,"model":artifact["name"],"features":artifact["features"],"loaded":True}

@app.get("/forecasts")
def forecasts(db: Session=Depends(get_db)):
    return [{"id":f.id,"product_id":f.product_id,"generated_at":f.generated_at,"target_week":f.target_week,"demand":f.demand,"model":f.model_name,"mae":f.mae,"rmse":f.rmse,"baseline_mae":f.baseline_mae} for f in db.query(Forecast).order_by(Forecast.generated_at.desc()).all()]

@app.post("/inventory/recommendation")
def recommendation(body: RecommendationIn, db: Session=Depends(get_db)):
    p=db.get(Product,body.product_id)
    if not p: raise HTTPException(404,"Producto no encontrado.")
    return {"product_id":p.id,"product_name":p.name,**recommend(body.forecast_units,p.stock,p.safety_stock,body.pending_units,body.coverage_days,p.lead_time_days)}

@app.post("/assistant/online")
def assistant_online(body: AssistantIn):
    from ai.groq_service import explain
    try: return {"answer":explain(body.scenario),"provider":"Groq"}
    except RuntimeError as exc: raise HTTPException(503,str(exc)) from exc

@app.post("/assistant/local")
def assistant_local(body: AssistantIn):
    from ai.ollama_service import explain
    try: return {"answer":explain(body.scenario),"provider":"Ollama"}
    except RuntimeError as exc: raise HTTPException(503,str(exc)) from exc

@app.post("/documents/ask")
def documents_ask(body: AskIn):
    from rag.service import ask
    try: return ask(body.question)
    except RuntimeError as exc: raise HTTPException(503,str(exc)) from exc

@app.post("/orders",status_code=201)
def create_order(body: OrderIn, db: Session=Depends(get_db)):
    order=PurchaseOrder(
        explanation=body.explanation,
        explanation_provider=body.explanation_provider,
    )
    db.add(order); db.flush()
    for line in body.items:
        p=db.get(Product,line.product_id)
        if not p: db.rollback(); raise HTTPException(404,f"Producto no encontrado: {line.product_id}")
        db.add(PurchaseOrderDetail(order_id=order.id,product_id=p.id,quantity=line.quantity,unit_cost=p.purchase_price))
    db.commit()
    return {
        "id":order.id,
        "status":order.status,
        "explanation":order.explanation,
        "explanation_provider":order.explanation_provider,
        "items":[x.model_dump() for x in body.items],
    }

@app.get("/orders/history")
def order_history(db: Session=Depends(get_db)):
    return [{
        "id":o.id,
        "created_at":o.created_at,
        "status":o.status,
        "explanation":o.explanation,
        "explanation_provider":o.explanation_provider,
        "items":[
            {
                "product_id":d.product_id,
                "product_name":db.get(Product,d.product_id).name,
                "quantity":d.quantity,
                "unit_cost":d.unit_cost,
            }
            for d in o.details
        ],
    } for o in db.query(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).all()]
