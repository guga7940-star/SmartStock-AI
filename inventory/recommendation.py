import math

def recommend(forecast_units: float, stock: int, safety_stock: int, pending_units: int, coverage_days: int, lead_time_days: int):
    # Forecast is weekly. When lead time exceeds requested coverage, scale mean daily demand to lead time.
    horizon = max(coverage_days, lead_time_days)
    demand = max(0.0, forecast_units) * horizon / 7
    amount = max(0, math.ceil(demand + safety_stock - stock - pending_units))
    return {"demand_during_coverage": round(demand, 2), "available_stock": stock, "safety_stock": safety_stock,
            "pending_units": pending_units, "coverage_days": horizon, "suggested_quantity": amount,
            "justification": f"ceil(max(0, {demand:.2f} de demanda + {safety_stock} de seguridad - {stock} disponibles - {pending_units} pendientes)) = {amount}."}
