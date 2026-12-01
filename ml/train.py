from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

FEATURES = ["lag1", "ma4", "ma8", "month", "week", "promotion", "trend"]

def weekly_frame(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.copy()
    data["date"] = pd.to_datetime(data["date"])
    weekly = data.set_index("date").resample("W").agg(quantity=("quantity", "sum"), promotion=("promotion", "mean"))
    weekly["lag1"] = weekly.quantity.shift(1)
    weekly["ma4"] = weekly.quantity.shift(1).rolling(4).mean()
    weekly["ma8"] = weekly.quantity.shift(1).rolling(8).mean()
    weekly["month"] = weekly.index.month
    weekly["week"] = weekly.index.isocalendar().week.astype(int)
    weekly["promotion"] = weekly.promotion.shift(1).fillna(0)
    weekly["trend"] = np.arange(len(weekly))
    return weekly.dropna()

def fit_evaluate(frame: pd.DataFrame, model_dir="models"):
    weekly = weekly_frame(frame)
    if len(weekly) < 12:
        raise ValueError("Se requieren al menos 12 semanas completas con historial para evaluar el modelo.")
    split = max(1, int(len(weekly) * .8))
    if len(weekly) - split < 2:
        split = len(weekly) - 2
    train, test = weekly.iloc[:split], weekly.iloc[split:]
    candidates = {"RandomForest": RandomForestRegressor(n_estimators=160, random_state=42, min_samples_leaf=2),
                  "GradientBoosting": GradientBoostingRegressor(random_state=42)}
    results = {}
    test_predictions = {}
    for name, model in candidates.items():
        model.fit(train[FEATURES], train.quantity)
        pred = np.maximum(0, model.predict(test[FEATURES]))
        test_predictions[name] = pred
        results[name] = {"mae": float(mean_absolute_error(test.quantity, pred)),
                         "rmse": float(np.sqrt(mean_squared_error(test.quantity, pred))), "model": model}
    baseline = test.lag1.to_numpy()
    test_predictions["Baseline"] = baseline
    base_mae = float(mean_absolute_error(test.quantity, baseline))
    base_rmse = float(np.sqrt(mean_squared_error(test.quantity,baseline)))
    best_name = min(results, key=lambda key: results[key]["mae"])
    if base_mae <= results[best_name]["mae"]:
        best_name, best_model = "Baseline", None
    else:
        best_model = candidates[best_name]
        best_model.fit(weekly[FEATURES], weekly.quantity)
    if best_model:
        job_path=Path(model_dir); job_path.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": best_model, "features": FEATURES, "name": best_name}, job_path / "latest.joblib")
    else:
        stale_model=Path(model_dir)/"latest.joblib"
        if stale_model.exists():
            stale_model.unlink()
    latest = weekly.iloc[-1]
    row = pd.DataFrame([{"lag1": latest.quantity, "ma4": weekly.quantity.tail(4).mean(), "ma8": weekly.quantity.tail(8).mean(),
                         "month": (weekly.index[-1] + pd.Timedelta(days=7)).month,
                         "week": int((weekly.index[-1] + pd.Timedelta(days=7)).isocalendar().week),
                         "promotion": 0, "trend": latest.trend + 1}])[FEATURES]
    predicted = float(latest.quantity if best_model is None else max(0, best_model.predict(row)[0]))
    actual=test.quantity.to_numpy()
    nonzero=actual != 0
    def pct_error(values):
        return float(np.mean(np.abs((actual[nonzero]-values[nonzero])/actual[nonzero]))*100) if nonzero.any() else None
    return {"demand": round(predicted, 2), "model": best_name, "mae": results[best_name]["mae"] if best_name != "Baseline" else base_mae,
            "rmse": results[best_name]["rmse"] if best_name != "Baseline" else base_rmse,
            "baseline_mae": base_mae,"baseline_rmse":base_rmse,"baseline_mape_nonzero_pct":pct_error(baseline),
            "mape_nonzero_pct": pct_error(test_predictions[best_name]),
            "zero_actual_weeks": int((~nonzero).sum()),
            "models": {name: {"mae": value["mae"], "rmse": value["rmse"], "mape_nonzero_pct": pct_error(test_predictions[name])} for name, value in results.items()},
            "test_comparison":[{"week":idx.date().isoformat(),"actual":float(actual[pos]),"baseline":float(baseline[pos]),**{name:float(values[pos]) for name,values in test_predictions.items() if name!="Baseline"}} for pos,idx in enumerate(test.index)],
            "test_weeks": len(test), "weekly": weekly.reset_index().rename(columns={"index":"week_start"}).to_dict(orient="records")}
