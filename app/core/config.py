"""
Configuración centralizada (env-vars) usando Pydantic Settings.
Cambia a `pydantic-settings` si usas Pydantic ≥ 2.0 (FastAPI ≥ 0.100)
"""
from pydantic import Field
from pydantic_settings import BaseSettings  # pip install pydantic-settings

class Settings(BaseSettings):
    # --------- NASA Earthdata ----------
    edl_token: str = Field(..., description="Token manual de Earthdata Login")
    
    # Opcional: mantén user/pass por si necesitas otros servicios
    edl_user: str = Field(default="", description="Usuario de Earthdata Login (opcional)")
    edl_pass: str = Field(default="", description="App-Password de Earthdata (opcional)")

    # --------- Servidor ----------------
    host: str = Field(default="0.0.0.0", description="Host de FastAPI")
    port: int = Field(default=8000, ge=1, le=65535, description="Puerto de FastAPI")

    # --------- Seguridad (opcional) ----
    cors_origins: str = Field(default="*", description="Orígenes permitidos (CORS)")

    class Config:
        # lee del archivo .env en la RAÍZ del proyecto
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

# Instancia única → la importas donde quieras
settings = Settings()