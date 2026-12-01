from pathlib import Path
from hashlib import sha256
import joblib

def model_path(product_id: str, model_dir="models"):
    key=sha256(product_id.encode("utf-8")).hexdigest()[:24]
    return Path(model_dir)/key/"latest.joblib"

def load_model(product_id: str, model_dir="models"):
    path=model_path(product_id,model_dir)
    if not path.exists():
        raise FileNotFoundError(f"No hay un modelo guardado para {product_id}.")
    return joblib.load(path)

def predict_with_saved_model(product_id: str, features: dict, model_dir="models"):
    artifact=load_model(product_id,model_dir)
    row=[features[name] for name in artifact["features"]]
    return max(0.0,float(artifact["model"].predict([row])[0]))
