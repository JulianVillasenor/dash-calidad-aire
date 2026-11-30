from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from ml_features import FEATURE_COLUMNS, fila_inferencia, preparar_supervisado
from train_model import entrenar


def datos_sinteticos(filas=240):
    fechas = pd.date_range("2026-01-01", periods=filas, freq="h", tz="UTC")
    hora = np.arange(filas)
    pm25 = 22 + 8 * np.sin(2 * np.pi * hora / 24) + hora * 0.01
    return pd.DataFrame({
        "fecha_hora": fechas,
        "pm2_5": pm25,
        "pm10": pm25 * 1.45,
        "ozono": 40 + 12 * np.cos(2 * np.pi * hora / 24),
        "dioxido_nitrogeno": 18 + pm25 * 0.3,
        "monoxido_carbono": 150 + pm25 * 4,
        "indice_aire_europeo": pm25 * 2,
    })


def test_preparacion_crea_objetivo_siguiente_hora():
    preparado = preparar_supervisado(datos_sinteticos(72))
    assert len(preparado) == 71
    assert preparado.iloc[0]["objetivo_pm2_5"] == preparado.iloc[1]["pm2_5_actual"]
    assert set(FEATURE_COLUMNS).issubset(preparado.columns)


def test_preparacion_descarta_huecos_temporales():
    datos = datos_sinteticos(72).drop(index=20)
    preparado = preparar_supervisado(datos)
    assert not ((preparado["fecha_objetivo"] - preparado["fecha_hora"]).dt.total_seconds() != 3600).any()


def test_entrenamiento_es_reproducible_y_genera_metricas():
    artefacto_1, metricas_1 = entrenar(datos_sinteticos())
    artefacto_2, metricas_2 = entrenar(datos_sinteticos())
    assert metricas_1["mae_modelo"] == pytest.approx(metricas_2["mae_modelo"], abs=1e-12)
    assert metricas_1["filas_entrenamiento"] > metricas_1["filas_prueba"] > 0
    assert artefacto_1["features"] == FEATURE_COLUMNS
    assert metricas_1["rmse_modelo"] >= metricas_1["mae_modelo"]


def test_fila_inferencia_respeta_el_contrato():
    fecha = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    registro = datos_sinteticos(1).iloc[0].to_dict()
    registro["fecha_hora"] = fecha
    matriz = fila_inferencia(registro)
    assert list(matriz.columns) == FEATURE_COLUMNS
    assert matriz.shape == (1, len(FEATURE_COLUMNS))
