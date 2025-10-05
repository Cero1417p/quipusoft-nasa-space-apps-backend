import pandas as pd
from datetime import date

RAIN_THR = 0.5  # mm/h

def calc_prob(hist: pd.DataFrame, target: date) -> float:
    # mismo día del año (sin importar año)
    doy = target.timetuple().tm_yday
    sub = hist[hist["time"].dt.dayofyear == doy]
    if sub.empty:
        return 0.0
    return (sub["rain"] >= RAIN_THR).mean()

def color_label(p: float) -> str:
    if p < 0.15:
        return "Verde – muy baja"
    if p < 0.35:
        return "Amarillo – baja"
    if p < 0.60:
        return "Naranja – moderada"
    return "Rojo – alta"

def best_slots(day: date) -> list[dict]:
    # franjas horarias dummy (puedes mejorar con horas locales)
    return [
        {"start": "09:00", "end": "11:00", "label": "Verde – muy baja"},
        {"start": "21:00", "end": "22:00", "label": "Amarillo – baja"},
    ]