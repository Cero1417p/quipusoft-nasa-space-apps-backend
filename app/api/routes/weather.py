"""
Módulo: weather.py
Rutas API para consultas meteorológicas usando datos de NASA.
"""
from fastapi import APIRouter, Query, HTTPException
from datetime import date
from app.core.nasa_clients import giovanni_rain
from app.models.schemas import RainProbResponse

router = APIRouter(tags=["weather"])


@router.get("/rain-prob", response_model=RainProbResponse)
async def rain_prob(
    lat: float = Query(..., example=-7.16, ge=-90, le=90, description="Latitud"),
    lon: float = Query(..., example=-78.52, ge=-180, le=180, description="Longitud"),
    day: date = Query(..., example="2026-02-20", description="Día objetivo"),
):
    """
    Devuelve probabilidad de lluvia > 0.5 mm/h para el día solicitado
    basada en la climatología 15-25 feb (2000-2023).
    
    Intenta obtener datos de Giovanni API primero, luego hace fallback
    automático a NASA POWER si es necesario.
    
    Args:
        lat: Latitud entre -90 y 90
        lon: Longitud entre -180 y 180
        day: Fecha objetivo en formato YYYY-MM-DD
    
    Returns:
        RainProbResponse con probabilidad y recomendaciones
    """
    try:
        print(f"\n{'='*70}")
        print(f"[Weather API] Nueva solicitud de probabilidad de lluvia")
        print(f"[Weather API] Ubicación: ({lat}, {lon})")
        print(f"[Weather API] Día objetivo: {day}")
        print(f"{'='*70}\n")
        
        # 1. Descarga serie histórica (15-25 feb, 2000-2023)
        # Esta función ahora intenta Giovanni y hace fallback a POWER automáticamente
        hist = await giovanni_rain(lat, lon, "2000-02-15", "2023-02-25")
        
        print(f"[Weather API] ✓ Datos históricos obtenidos: {len(hist)} registros")
        
        # 2. Calcula probabilidad para el día solicitado
        from app.core.clima import calc_prob, color_label, best_slots
        
        prob = calc_prob(hist, day)
        label = color_label(prob)
        slots = best_slots(day)
        
        print(f"[Weather API] ✓ Probabilidad calculada: {prob:.2%}")
        print(f"[Weather API] ✓ Etiqueta: {label}\n")
        
        return RainProbResponse(
            lat=lat,
            lon=lon,
            day=day,
            prob_rain=prob,
            label=label,
            best_slots=slots,
        )
        
    except Exception as e:
        print(f"\n[Weather API] ✗ Error procesando solicitud: {str(e)}\n")
        
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Error calculando probabilidad de lluvia",
                "message": str(e),
                "location": {"lat": lat, "lon": lon},
                "day": str(day)
            }
        )


@router.get("/rain-history")
async def rain_history(
    lat: float = Query(..., example=-7.16, ge=-90, le=90, description="Latitud"),
    lon: float = Query(..., example=-78.52, ge=-180, le=180, description="Longitud"),
    start: str = Query(..., example="2023-01-01", description="Fecha inicio YYYY-MM-DD"),
    end: str = Query(..., example="2023-12-31", description="Fecha fin YYYY-MM-DD"),
):
    """
    Endpoint adicional para obtener datos históricos de precipitación.
    Útil para análisis y debugging.
    
    Args:
        lat: Latitud entre -90 y 90
        lon: Longitud entre -180 y 180
        start: Fecha inicio en formato YYYY-MM-DD
        end: Fecha fin en formato YYYY-MM-DD
    
    Returns:
        JSON con datos históricos y estadísticas
    """
    try:
        print(f"\n{'='*70}")
        print(f"[History API] Solicitud de datos históricos")
        print(f"[History API] Ubicación: ({lat}, {lon})")
        print(f"[History API] Período: {start} a {end}")
        print(f"{'='*70}\n")
        
        # Obtiene datos históricos (con fallback automático)
        hist = await giovanni_rain(lat, lon, start, end)
        
        print(f"[History API] ✓ Datos obtenidos: {len(hist)} registros\n")
        
        # Calcula estadísticas
        stats = {
            "total_records": len(hist),
            "total_rain_mm": float(hist['rain'].sum()),
            "avg_rain_mm": float(hist['rain'].mean()),
            "max_rain_mm": float(hist['rain'].max()),
            "min_rain_mm": float(hist['rain'].min()),
            "rainy_days": int((hist['rain'] > 0).sum()),
            "dry_days": int((hist['rain'] == 0).sum())
        }
        
        return {
            "status": "success",
            "location": {
                "latitude": lat,
                "longitude": lon
            },
            "period": {
                "start": start,
                "end": end
            },
            "statistics": stats,
            "data": hist.to_dict(orient="records")
        }
        
    except Exception as e:
        print(f"\n[History API] ✗ Error: {str(e)}\n")
        
        raise HTTPException(
            status_code=500,
            detail={
                "error": "Error obteniendo datos históricos",
                "message": str(e),
                "location": {"lat": lat, "lon": lon},
                "period": {"start": start, "end": end}
            }
        )


@router.get("/health")
async def health_check():
    """
    Endpoint de health check para verificar que el servicio está funcionando.
    """
    try:
        from app.core.edl_token import get_token
        
        # Verifica que el token esté configurado
        token = await get_token()
        token_status = "configured" if token else "missing"
        
        return {
            "status": "healthy",
            "service": "Weather API",
            "token": token_status,
            "endpoints": [
            "/rain-prob",
            "/rain-history",
            "/rain",
            "/health"
                ]
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }
    
# ENDPOINT PARA LLUIVIA DE OPEN-METEO 
@router.get("/rain")
async def get_rain(
    lat: float = Query(..., example=-7.16, ge=-90, le=90, description="Latitud"),
    lon: float = Query(..., example=-78.52, ge=-180, le=180, description="Longitud"),
    start: str = Query(..., example="2023-01-01", description="Fecha inicio YYYY-MM-DD"),
    end: str = Query(..., example="2023-01-10", description="Fecha fin YYYY-MM-DD"),
):
    """
    Devuelve serie de lluvia diaria (mm/día) entre dos fechas.
    Intenta: Giovanni → NASA POWER → Open-Meteo (automáticamente).
    """
    try:
        df = await giovanni_rain(lat, lon, start, end)
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={"error": "Error obteniendo datos de lluvia", "message": str(e)}
        )