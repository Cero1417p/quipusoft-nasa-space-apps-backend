import aiohttp
import pandas as pd
from datetime import datetime as dt

OPENMETEO_URL = "https://archive-api.open-meteo.com/v1/era5"

async def openmeteo_rain(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    """
    Descarga lluvia diaria desde Open-Meteo (ERA5 reanalysis).
    Devuelve DataFrame con columnas [time, rain] en mm/día.
    
    Args:
        lat: Latitud (ej: -7.16)
        lon: Longitud (ej: -78.52)
        start: Fecha inicio YYYY-MM-DD
        end: Fecha fin YYYY-MM-DD
    
    Returns:
        pd.DataFrame con columnas [time, rain]
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start,
        "end_date": end,
        "daily": "rain_sum",
        "timezone": "auto"
    }

    async with aiohttp.ClientSession() as session:
        async with session.get(OPENMETEO_URL, params=params) as resp:
            if resp.status != 200:
                text = await resp.text()
                raise Exception(f"Open-Meteo error {resp.status}: {text[:200]}")

            data = await resp.json()

    daily = data.get("daily", {})
    times = daily.get("time", [])
    rain = daily.get("rain_sum", [])

    if not times or not rain:
        raise Exception("No hay datos de lluvia en la respuesta de Open-Meteo")

    df = pd.DataFrame({
        "time": pd.to_datetime(times),
        "rain": [max(0, v) if v is not None else 0.0 for v in rain]
    })

    return df.sort_values("time").reset_index(drop=True)