"""
Módulo: nasa_clients.py
Acceso a distintos servicios NASA sin que el resto del código
tenga que preocuparse por tokens ni formatos.
"""
import io
import aiohttp
import pandas as pd
from datetime import datetime as dt
from app.core.edl_token import get_token

# -----------------------------------------------------------
# Giovanni API - Con fallback automático a NASA POWER
# -----------------------------------------------------------
GIO_API_URL = "https://api.giovanni.earthdata.nasa.gov"
GPM_DAILY = "GPM_3IMERGDL_06_precipitationCal"  # Dataset diario


async def giovanni_rain(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    """
    Descarga serie histórica de lluvia entre start y end (formato YYYY-MM-DD).
    Devuelve DataFrame con columnas [time, rain] en mm/día.
    
    Intenta múltiples métodos automáticamente:
    1. Giovanni API con token
    2. NASA POWER (fallback automático, no requiere token)
    
    Args:
        lat: Latitud (ej: -7.16)
        lon: Longitud (ej: -78.52)
        start: Fecha inicio YYYY-MM-DD
        end: Fecha fin YYYY-MM-DD
    
    Returns:
        pd.DataFrame con columnas [time, rain]
    """
    print(f"[Giovanni] Solicitando datos para ({lat}, {lon}) desde {start} hasta {end}")
    
    # Método 1: Intenta con Giovanni API
    try:
        print("[Giovanni] Intentando con Giovanni API...")
        df = await _giovanni_api_method(lat, lon, start, end)
        print(f"[Giovanni] ✓ Éxito con Giovanni API: {len(df)} registros")
        return df
    except Exception as e:
        print(f"[Giovanni] ✗ Giovanni API falló: {str(e)[:100]}")
    
    # Método 2: Fallback automático a NASA POWER
    try:
        print("[Giovanni] → Usando NASA POWER como fallback...")
        df = await _nasa_power_fallback(lat, lon, start, end)
        print(f"[Giovanni] ✓ Éxito con NASA POWER: {len(df)} registros")
        return df
    except Exception as e:
        print(f"[Giovanni] ✗ NASA POWER también falló: {str(e)[:100]}")
        raise Exception(
            f"No se pudieron obtener datos de precipitación.\n"
            f"Giovanni error: {str(e)[:200]}"
        )


async def _giovanni_api_method(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    """
    Método 1: Usando api.giovanni.earthdata.nasa.gov
    Prueba múltiples endpoints y formatos.
    """
    token = await get_token()
    
    # Lista de endpoints posibles
    endpoints_to_try = [
        f"{GIO_API_URL}/timeseries",
        f"{GIO_API_URL}/data/timeseries",
        f"{GIO_API_URL}/v1/timeseries",
    ]
    
    # Lista de formatos a probar
    formats_to_try = ["JSON", "CSV"]
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/csv, */*"
    }
    
    last_error = None
    
    async with aiohttp.ClientSession() as session:
        # Prueba cada combinación de endpoint + formato
        for endpoint in endpoints_to_try:
            for fmt in formats_to_try:
                try:
                    params = {
                        "data": GPM_DAILY,
                        "location": f"[{lat},{lon}]",
                        "time": f"{start}T00:00:00Z/{end}T23:59:59Z",
                        "format": fmt,
                    }
                    
                    print(f"  Probando: {endpoint} con formato {fmt}")
                    
                    async with session.get(
                        endpoint,
                        params=params,
                        headers=headers,
                        timeout=aiohttp.ClientTimeout(total=60)
                    ) as resp:
                        print(f"  Status: {resp.status}")
                        
                        if resp.status == 200:
                            content_type = resp.headers.get('Content-Type', '').lower()
                            
                            # Intenta parsear según el content-type
                            if 'json' in content_type:
                                data = await resp.json()
                                return _parse_giovanni_json(data)
                            elif 'csv' in content_type or 'text' in content_type:
                                text = await resp.text()
                                return _parse_giovanni_csv(text)
                            else:
                                # Intenta auto-detectar
                                text = await resp.text()
                                if text.strip().startswith('{') or text.strip().startswith('['):
                                    import json
                                    data = json.loads(text)
                                    return _parse_giovanni_json(data)
                                else:
                                    return _parse_giovanni_csv(text)
                        else:
                            error_text = await resp.text()
                            last_error = f"{endpoint} Status {resp.status}: {error_text[:200]}"
                            
                except Exception as e:
                    last_error = f"{endpoint}: {str(e)}"
                    continue
    
    # Si llegamos aquí, todos los intentos fallaron
    raise Exception(f"Todos los endpoints de Giovanni fallaron. Último error: {last_error}")


async def _nasa_power_fallback(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    """
    Método de fallback usando NASA POWER API.
    No requiere autenticación y es muy confiable.
    """
    # Convierte fechas al formato YYYYMMDD
    start_fmt = start.replace("-", "")
    end_fmt = end.replace("-", "")
    
    url = "https://power.larc.nasa.gov/api/temporal/daily/point"
    
    params = {
        "parameters": "PRECTOTCORR",  # Precipitación total corregida
        "community": "AG",  # Agricultura
        "longitude": lon,
        "latitude": lat,
        "start": start_fmt,
        "end": end_fmt,
        "format": "JSON"
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.get(
            url,
            params=params,
            timeout=aiohttp.ClientTimeout(total=60)
        ) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                raise Exception(f"NASA POWER error {resp.status}: {error_text[:300]}")
            
            data = await resp.json()
    
    # Extrae datos de precipitación
    precip_data = data.get("properties", {}).get("parameter", {}).get("PRECTOTCORR", {})
    
    if not precip_data:
        raise Exception("No hay datos de precipitación en la respuesta de NASA POWER")
    
    # Convierte a DataFrame
    records = []
    for date_str, value in precip_data.items():
        if value != -999:  # -999 = dato faltante
            records.append({
                "time": pd.to_datetime(date_str, format="%Y%m%d"),
                "rain": value
            })
    
    if not records:
        raise Exception("Todos los datos de precipitación están marcados como faltantes")
    
    df = pd.DataFrame(records)
    df = df.sort_values("time").reset_index(drop=True)
    
    return df


def _parse_giovanni_json(data: dict) -> pd.DataFrame:
    """
    Parsea respuesta JSON de Giovanni.
    Soporta múltiples formatos posibles.
    """
    times = None
    values = None
    
    # Intenta diferentes estructuras comunes
    if "data" in data:
        times = data["data"].get("time", data["data"].get("times"))
        values = data["data"].get("values", data["data"].get("precipitation"))
    elif "timeseries" in data:
        if isinstance(data["timeseries"], list):
            times = [item.get("time", item.get("date")) for item in data["timeseries"]]
            values = [item.get("value", item.get("precipitation", item.get("rain"))) 
                     for item in data["timeseries"]]
        else:
            times = data["timeseries"].get("time", data["timeseries"].get("times"))
            values = data["timeseries"].get("values", data["timeseries"].get("precipitation"))
    elif "time" in data and "values" in data:
        times = data["time"]
        values = data["values"]
    elif "results" in data:
        times = data["results"].get("time", data["results"].get("times"))
        values = data["results"].get("values", data["results"].get("data"))
    
    if not times or not values:
        raise Exception(
            f"Formato JSON no reconocido. Claves encontradas: {list(data.keys())}"
        )
    
    # Crea DataFrame
    df = pd.DataFrame({
        "time": pd.to_datetime(times),
        "rain": values
    })
    
    return df.sort_values("time").reset_index(drop=True)


def _parse_giovanni_csv(text: str) -> pd.DataFrame:
    """
    Parsea respuesta CSV de Giovanni.
    """
    # Intenta leer el CSV
    df = pd.read_csv(io.StringIO(text))
    
    # Detecta columnas de tiempo
    time_cols = [col for col in df.columns if col.lower() in ['time', 'date', 'datetime', 'timestamp']]
    if not time_cols:
        raise Exception(f"No se encontró columna de tiempo en CSV. Columnas: {list(df.columns)}")
    
    time_col = time_cols[0]
    
    # Detecta columna de precipitación
    rain_cols = [col for col in df.columns if any(x in col.lower() for x in ['precip', 'rain', 'mean', 'value'])]
    if not rain_cols:
        # Si solo hay 2 columnas, asume que la segunda es la precipitación
        if len(df.columns) == 2:
            rain_col = [col for col in df.columns if col != time_col][0]
        else:
            raise Exception(f"No se encontró columna de precipitación en CSV. Columnas: {list(df.columns)}")
    else:
        rain_col = rain_cols[0]
    
    # Crea DataFrame limpio
    result = pd.DataFrame({
        "time": pd.to_datetime(df[time_col]),
        "rain": pd.to_numeric(df[rain_col], errors='coerce')
    })
    
    # Elimina valores NaN
    result = result.dropna()
    
    return result.sort_values("time").reset_index(drop=True)


# -----------------------------------------------------------
# OPeNDAP – punto único, un día (netCDF → ASCII)
# -----------------------------------------------------------
async def opendap_point(lat: float, lon: float, date: dt.date) -> float:
    """
    Devuelve lluvia instantánea (mm/h) para lat/lon/date.
    Útil cuando quieres solo 1 valor específico.
    """
    token = await get_token()
    doy = date.timetuple().tm_yday
    
    # Índices aproximados grid 0.1°
    lat_idx = int((lat + 60) * 10)
    lon_idx = int((lon + 180) * 10)
    
    url = (
        f"https://gpm1.gesdisc.eosdis.nasa.gov/opendap/hyrax/"
        f"GPM_L3/GPM_3IMERGHH.06/{date.year}/{doy:03d}/"
        f"3B-HHR.MS.MRG.3IMERG.{date.strftime('%Y%m%d')}-S000000-E002959.0000.V06B.HDF5.nc4"
        f".ascii?precipitationCal[0:1:0][{lat_idx}][{lon_idx}]"
    )

    async with aiohttp.ClientSession() as session:
        async with session.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=aiohttp.ClientTimeout(total=30)
        ) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                raise Exception(f"OPeNDAP error {resp.status}: {error_text[:200]}")
            
            text = await resp.text()

    # Parse columna ASCII devuelta por Hyrax
    for line in text.splitlines():
        if line.startswith("precipitationCal"):
            return float(line.split(",")[1])
    
    return 0.0


# -----------------------------------------------------------
# Data Rods – series hidrológicas (caudal, humedad, etc.)
# -----------------------------------------------------------
async def rods_series(lat: float, lon: float, var: str, start: str, end: str) -> pd.DataFrame:
    """
    var: GLDAS_CLSM025_DA1_PM_QSM
    start/end: YYYY-MM-DD
    Devuelve DataFrame con [time, valor].
    """
    token = await get_token()
    
    # Formato requerido por Rods
    url = (
        f"https://hydro1.gesdisc.eosdis.nasa.gov/dods/{var}.ascii?"
        f"lat[{lat}],lon[{lon}],time[{start}T00:00:00Z:{end}T23:59:59Z]"
    )
    
    async with aiohttp.ClientSession() as session:
        async with session.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=aiohttp.ClientTimeout(total=60)
        ) as resp:
            if resp.status != 200:
                error_text = await resp.text()
                raise Exception(f"Data Rods error {resp.status}: {error_text[:200]}")
            
            text = await resp.text()

    # ASCII multilinea → DataFrame
    df = pd.read_csv(
        io.StringIO(text),
        skiprows=1,
        delim_whitespace=True,
        names=["time", var.lower()]
    )
    df["time"] = pd.to_datetime(df["time"], errors="coerce")
    
    return df.dropna()