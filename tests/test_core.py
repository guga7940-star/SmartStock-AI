from inventory.recommendation import recommend
from ml.train import fit_evaluate
from ml import train as train_module
import pandas as pd
import pytest

def test_recommendation_covers_lead_time_and_pending():
    result=recommend(14,10,5,3,7,14)
    assert result["coverage_days"]==14
    assert result["suggested_quantity"]==20

def test_forecast_uses_temporal_evaluation():
    dates=pd.date_range("2025-01-01",periods=210,freq="D")
    frame=pd.DataFrame({"date":dates,"quantity":[4+i%7 for i in range(len(dates))],"promotion":False})
    result=fit_evaluate(frame,model_dir="/tmp/smartstock-test-models")
    assert result["test_weeks"]>=2
    assert result["demand"]>=0
    assert result["baseline_mae"]>=0

def test_forecast_rejects_short_history():
    frame=pd.DataFrame({"date":pd.date_range("2025-01-01",periods=30),"quantity":1,"promotion":False})
    with pytest.raises(ValueError): fit_evaluate(frame)

def test_selected_estimator_is_refit_on_full_history(monkeypatch,tmp_path):
    fitted_rows=[]
    class TrendModel:
        def __init__(self,*args,**kwargs): pass
        def fit(self,x,y):
            fitted_rows.append(len(y)); return self
        def predict(self,x): return 70+49*x["trend"].to_numpy()
    monkeypatch.setattr(train_module,"RandomForestRegressor",TrendModel)
    monkeypatch.setattr(train_module,"GradientBoostingRegressor",TrendModel)
    monkeypatch.setattr(train_module.joblib,"dump",lambda *args,**kwargs:None)
    dates=pd.date_range("2025-01-06",periods=210,freq="D")
    frame=pd.DataFrame({"date":dates,"quantity":[10+7*(i//7) for i in range(len(dates))],"promotion":False})
    result=fit_evaluate(frame,model_dir=str(tmp_path))
    full_feature_rows=len(train_module.weekly_frame(frame))
    assert result["model"] in {"RandomForest","GradientBoosting"}
    assert fitted_rows[-1]==full_feature_rows
    assert len(fitted_rows)==3

def test_baseline_selection_removes_stale_estimator(tmp_path):
    model_dir=tmp_path/"baseline"
    model_dir.mkdir()
    stale=model_dir/"latest.joblib"
    stale.write_text("stale model")
    dates=pd.date_range("2025-01-06",periods=210,freq="D")
    frame=pd.DataFrame({"date":dates,"quantity":5,"promotion":False})
    result=fit_evaluate(frame,model_dir=str(model_dir))
    assert result["model"]=="Baseline"
    assert not stale.exists()

def test_rag_fingerprint_changes_when_pdf_model_or_index_version_changes(monkeypatch):
    from rag import service
    fingerprint=service.fingerprint
    collection_needs_rebuild=service.collection_needs_rebuild
    original=fingerprint(b"manual version 1","embed-v1")
    assert original!=fingerprint(b"manual version 2","embed-v1")
    assert original!=fingerprint(b"manual version 1","embed-v2")
    current_version=service.INDEX_VERSION
    monkeypatch.setattr(service,"INDEX_VERSION",current_version+"-next")
    assert original!=fingerprint(b"manual version 1","embed-v1")
    class Collection:
        metadata={"source_fingerprint":original}
        def count(self): return 3
    assert not collection_needs_rebuild(Collection(),original)
    assert collection_needs_rebuild(Collection(),"changed")
    assert collection_needs_rebuild(None,original)
