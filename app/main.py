"""
NASA-Clima API
FastAPI backend que consume Giovanni, GES-DISC, Data Rods
y expone endpoints para Next.js
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes.weather import router as weather_router

# Instancia principal de FastAPI
app = FastAPI(
    title="NASA-Clima API",
    description="Consulta probabilidad de lluvia con datos históricos de la NASA",
    version="1.0.0",
)

# CORS: permite que Next.js (u otros front) llamen al backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://will-it-rain-rust.vercel.app/"],  # en producción cambiarlo por el dominio real
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)

# Registra los routers
app.include_router(weather_router, prefix="/api/v1")

# Health check
@app.get("/")
def root():
    return {"message": "NASA-Clima API v1.0.0 en línea"}