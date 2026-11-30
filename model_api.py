"""API REST que despliega el modelo y registra sus predicciones."""

import os
from datetime import timedelta
from pathlib import Path

import joblib
import mysql.connector
from fastapi import FastAPI, HTTPException

from ml_features import fila_inferencia

MODEL_PATH = Path(os.getenv("MODEL_PATH", "/models/pm25_model.joblib"))
app = FastAPI(title="API de predicción PM2.5", version="1.0.0")
_cache = {"mtime": None, "artifact": None}


def conexion_db():
    return mysql.connector.connect(
        host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "3306")),
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        database=os.environ["DB_NAME"], connection_timeout=10,
    )


def cargar_modelo():
    if not MODEL_PATH.exists():
        raise HTTPException(status_code=503, detail="El modelo todavía no está disponible")
    mtime = MODEL_PATH.stat().st_mtime_ns
    if _cache["mtime"] != mtime:
        _cache["artifact"] = joblib.load(MODEL_PATH)
        _cache["mtime"] = mtime
    return _cache["artifact"]


def ultima_observacion(conexion):
    consulta = """
        SELECT fecha_hora, pm2_5, pm10, ozono, dioxido_nitrogeno,
               monoxido_carbono, indice_aire_europeo
        FROM mediciones_aire
        WHERE fecha_hora <= UTC_TIMESTAMP() AND pm2_5 IS NOT NULL
        ORDER BY fecha_hora DESC LIMIT 1
    """
    with conexion.cursor(dictionary=True) as cursor:
        cursor.execute(consulta)
        return cursor.fetchone()


def calcular_deriva(x, artefacto):
    medias, desviaciones = artefacto["training_mean"], artefacto["training_std"]
    valores = {columna: abs((float(x.iloc[0][columna]) - medias[columna]) / desviaciones[columna])
               for columna in artefacto["features"]}
    return max(valores.values()), valores


@app.get("/health")
def health():
    artefacto = cargar_modelo()
    return {"status": "ok", "version_modelo": artefacto["metrics"]["version_modelo"]}


@app.post("/predict/latest")
def predict_latest():
    artefacto = cargar_modelo()
    conexion = conexion_db()
    try:
        registro = ultima_observacion(conexion)
        if not registro:
            raise HTTPException(status_code=503, detail="No hay observaciones disponibles")
        x = fila_inferencia(registro)
        prediccion = max(0.0, float(artefacto["model"].predict(x)[0]))
        deriva, detalle_deriva = calcular_deriva(x, artefacto)
        fecha_objetivo = registro["fecha_hora"] + timedelta(hours=1)
        version = artefacto["metrics"]["version_modelo"]
        consulta = """
            INSERT INTO predicciones_pm25
            (version_modelo, fecha_origen, fecha_objetivo, pm2_5_actual, pm2_5_predicho, deriva_max_z)
            VALUES (%s,%s,%s,%s,%s,%s)
            ON DUPLICATE KEY UPDATE pm2_5_predicho=VALUES(pm2_5_predicho),
                                    deriva_max_z=VALUES(deriva_max_z), creado_en=CURRENT_TIMESTAMP
        """
        with conexion.cursor() as cursor:
            cursor.execute(consulta, (version, registro["fecha_hora"], fecha_objetivo,
                                      registro["pm2_5"], prediccion, deriva))
        conexion.commit()
        return {
            "version_modelo": version,
            "fecha_origen": registro["fecha_hora"].isoformat(),
            "fecha_objetivo": fecha_objetivo.isoformat(),
            "pm2_5_actual": registro["pm2_5"],
            "pm2_5_predicho": round(prediccion, 3),
            "deriva_max_z": round(deriva, 3),
            "estado_deriva": "alerta" if deriva >= 3 else "normal",
            "detalle_deriva": {k: round(v, 3) for k, v in detalle_deriva.items()},
            "metricas_validacion": artefacto["metrics"],
        }
    finally:
        conexion.close()
