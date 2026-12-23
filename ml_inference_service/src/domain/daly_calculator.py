import numpy as np

# Mappa tra nomi inquinanti dell'API/IoT e nome modello (.pkl)
INPUT_TO_MODEL_KEY: dict[str, str] = {
    "pm25": "pm25",
    "no2": "no2",
    "o3": "ozone",
    "pah": "hap",
}


def predict_daly_from_model(model, exposure_value: float) -> float:
    """Esegue predizione ln(1 + DALY) e riporta in scala originale DALY."""
    if exposure_value <= 0:
        return 0.0
    x = np.array([[float(exposure_value)]], dtype=float)
    pred_log = float(model.predict(x)[0])
    daly = float(np.expm1(pred_log))
    return max(0.0, daly)