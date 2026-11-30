"""Transformaciones compartidas por entrenamiento e inferencia."""

import math

import pandas as pd

RAW_FEATURES = [
    "pm2_5", "pm10", "ozono", "dioxido_nitrogeno",
    "monoxido_carbono", "indice_aire_europeo",
]
FEATURE_COLUMNS = [
    "pm2_5_actual", "pm10", "ozono", "dioxido_nitrogeno",
    "monoxido_carbono", "indice_aire_europeo", "hora_sin",
    "hora_cos", "dia_semana",
]


def agregar_caracteristicas(datos: pd.DataFrame) -> pd.DataFrame:
    """Crea variables temporales y conserva una copia del PM2.5 actual."""
    resultado = datos.copy()
    resultado["fecha_hora"] = pd.to_datetime(resultado["fecha_hora"], utc=True)
    resultado = resultado.sort_values("fecha_hora").drop_duplicates("fecha_hora")
    resultado["pm2_5_actual"] = resultado["pm2_5"]
    hora = resultado["fecha_hora"].dt.hour
    resultado["hora_sin"] = hora.map(lambda valor: math.sin(2 * math.pi * valor / 24))
    resultado["hora_cos"] = hora.map(lambda valor: math.cos(2 * math.pi * valor / 24))
    resultado["dia_semana"] = resultado["fecha_hora"].dt.dayofweek
    return resultado


def preparar_supervisado(datos: pd.DataFrame) -> pd.DataFrame:
    """Genera el objetivo PM2.5 de la hora siguiente sin mezclar el futuro."""
    resultado = agregar_caracteristicas(datos)
    resultado["objetivo_pm2_5"] = resultado["pm2_5"].shift(-1)
    resultado["fecha_objetivo"] = resultado["fecha_hora"].shift(-1)
    # Solo son pares consecutivos; evita unir huecos de adquisición.
    consecutiva = (resultado["fecha_objetivo"] - resultado["fecha_hora"]).dt.total_seconds() == 3600
    return resultado.loc[consecutiva].dropna(subset=FEATURE_COLUMNS + ["objetivo_pm2_5"])


def fila_inferencia(registro: dict) -> pd.DataFrame:
    """Convierte la observación más reciente a la matriz esperada por el modelo."""
    return agregar_caracteristicas(pd.DataFrame([registro]))[FEATURE_COLUMNS]
