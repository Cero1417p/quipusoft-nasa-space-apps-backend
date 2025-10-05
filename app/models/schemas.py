"""
Esquemas de entrada/salida (validación automática)
"""
from pydantic import BaseModel, Field
from datetime import date
from typing import List

# ---------- ENTRADA ----------
class RainProbRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90, example=-7.16)
    lon: float = Field(..., ge=-180, le=180, example=-78.52)
    day: date = Field(..., example="2026-02-20")

# ---------- SALIDA ----------
class Slot(BaseModel):
    start: str
    end: str
    label: str

class RainProbResponse(BaseModel):
    lat: float
    lon: float
    day: date
    prob_rain: float = Field(..., ge=0, le=1, description="Probabilidad 0-1")
    label: str = Field(..., description="Etiqueta de color")
    best_slots: List[Slot]
    