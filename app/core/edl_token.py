"""
Módulo: edl_token.py
Gestión de token manual de NASA Earthdata Login.
- Usa un token pre-generado (no expira automáticamente)
- Cache simple en memoria
"""
from app.core.config import settings

TOKEN: str | None = None

async def get_token(force: bool = False) -> str:
    """
    Retorna el token manual configurado en .env
    
    Args:
        force: Si es True, recarga el token desde config (útil si cambió)
    
    Returns:
        str: Bearer token de NASA EDL
    
    Raises:
        Exception: Si EDL_TOKEN no está configurado en .env
    """
    global TOKEN
    
    # Carga el token la primera vez o si se fuerza
    if TOKEN is None or force:
        if not settings.edl_token:
            raise Exception(
                "EDL_TOKEN no está configurado.\n"
                "Por favor agrega EDL_TOKEN=tu_token en tu archivo .env\n"
                "Genera tu token en: https://urs.earthdata.nasa.gov/home"
            )
        
        TOKEN = settings.edl_token
        print("[EDL] Token cargado desde configuración")
    
    return TOKEN

def get_token_sync() -> str:
    """
    Versión síncrona para usar fuera de funciones async.
    
    Returns:
        str: Bearer token de NASA EDL
    """
    if not settings.edl_token:
        raise Exception(
            "EDL_TOKEN no está configurado.\n"
            "Genera tu token en: https://urs.earthdata.nasa.gov/home"
        )
    return settings.edl_token