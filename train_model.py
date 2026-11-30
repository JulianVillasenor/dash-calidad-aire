"""Entrena, evalúa y registra el modelo de PM2.5 de la siguiente hora."""

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import mysql.connector
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from ml_features import FEATURE_COLUMNS, preparar_supervisado

MODEL_PATH = Path(os.getenv("MODEL_PATH", "/models/pm25_model.joblib"))


def conexion_db():
    return mysql.connector.connect(
        host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"], connection_timeout=10,
    )


def leer_datos(conexion) -> pd.DataFrame:
    consulta = """
        SELECT fecha_hora, pm2_5, pm10, ozono, dioxido_nitrogeno,
               monoxido_carbono, indice_aire_europeo
        FROM mediciones_aire
        WHERE fecha_hora <= UTC_TIMESTAMP()
        ORDER BY fecha_hora
    """
    with conexion.cursor(dictionary=True) as cursor:
        cursor.execute(consulta)
        return pd.DataFrame(cursor.fetchall())


def entrenar(datos: pd.DataFrame) -> tuple[dict, dict]:
    supervisado = preparar_supervisado(datos)
    if len(supervisado) < 48:
        raise ValueError(f"Se requieren al menos 48 pares horarios; disponibles: {len(supervisado)}")
    corte = max(24, int(len(supervisado) * 0.8))
    if corte >= len(supervisado):
        corte = len(supervisado) - 12
    entrenamiento, prueba = supervisado.iloc[:corte], supervisado.iloc[corte:]
    x_train, y_train = entrenamiento[FEATURE_COLUMNS], entrenamiento["objetivo_pm2_5"]
    x_test, y_test = prueba[FEATURE_COLUMNS], prueba["objetivo_pm2_5"]

    modelo = RandomForestRegressor(
        n_estimators=250, min_samples_leaf=2, random_state=42, n_jobs=1,
    )
    modelo.fit(x_train, y_train)
    prediccion = modelo.predict(x_test)
    baseline = x_test["pm2_5_actual"].to_numpy()
    entrenado_en = datetime.now(timezone.utc).replace(microsecond=0)
    version = entrenado_en.strftime("pm25-%Y%m%dT%H%M%SZ")
    metricas = {
        "version_modelo": version,
        "entrenado_en": entrenado_en.isoformat(),
        "filas_entrenamiento": len(entrenamiento),
        "filas_prueba": len(prueba),
        "mae_modelo": float(mean_absolute_error(y_test, prediccion)),
        "rmse_modelo": float(mean_squared_error(y_test, prediccion) ** 0.5),
        "r2_modelo": float(r2_score(y_test, prediccion)) if len(y_test) > 1 else None,
        "mae_baseline": float(mean_absolute_error(y_test, baseline)),
        "inicio_prueba": prueba["fecha_hora"].min().isoformat(),
        "fin_prueba": prueba["fecha_hora"].max().isoformat(),
    }
    artefacto = {
        "model": modelo,
        "features": FEATURE_COLUMNS,
        "metrics": metricas,
        "training_mean": x_train.mean().to_dict(),
        "training_std": x_train.std().replace(0, np.nan).fillna(1).to_dict(),
    }
    return artefacto, metricas


def guardar(artefacto: dict, metricas: dict, conexion) -> None:
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporal = MODEL_PATH.with_suffix(".tmp")
    joblib.dump(artefacto, temporal)
    temporal.replace(MODEL_PATH)
    MODEL_PATH.with_suffix(".metrics.json").write_text(
        json.dumps(metricas, indent=2, ensure_ascii=False), encoding="utf-8")
    consulta = """
        INSERT INTO ejecuciones_modelo
        (version_modelo, entrenado_en, filas_entrenamiento, filas_prueba,
         mae_modelo, rmse_modelo, r2_modelo, mae_baseline, ruta_artefacto)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE mae_modelo=VALUES(mae_modelo)
    """
    valores = (metricas["version_modelo"], metricas["entrenado_en"].replace("T", " ").replace("+00:00", ""),
               metricas["filas_entrenamiento"], metricas["filas_prueba"], metricas["mae_modelo"],
               metricas["rmse_modelo"], metricas["r2_modelo"], metricas["mae_baseline"], str(MODEL_PATH))
    with conexion.cursor() as cursor:
        cursor.execute(consulta, valores)
    conexion.commit()


def main():
    intentos = int(os.getenv("TRAIN_MAX_ATTEMPTS", "30"))
    for intento in range(1, intentos + 1):
        conexion = conexion_db()
        try:
            artefacto, metricas = entrenar(leer_datos(conexion))
            guardar(artefacto, metricas, conexion)
            print(json.dumps(metricas, indent=2, ensure_ascii=False))
            return
        except ValueError as error:
            if intento == intentos:
                raise
            print(f"Datos insuficientes ({error}); reintento {intento}/{intentos}", flush=True)
        finally:
            conexion.close()
        time.sleep(10)


if __name__ == "__main__":
    main()
