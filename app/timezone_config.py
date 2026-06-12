"""Configuracion centralizada de zona horaria.

Lee la variable de entorno TZ. Por defecto Europe/Madrid.
"""
import os
from zoneinfo import ZoneInfo

TZ_NAME: str = os.getenv("TZ", "Europe/Madrid")
APP_TZ: ZoneInfo = ZoneInfo(TZ_NAME)
