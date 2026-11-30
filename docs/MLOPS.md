# Evidencias del ciclo MLOps

## 1. Definición del problema

Se busca anticipar PM2.5 una hora adelante para apoyar la detección temprana de
cambios en calidad del aire. Es una regresión temporal y la métrica principal es
MAE en µg/m³, interpretable en la unidad original.

## 2. Datos y preparación

`collector.py` descarga datos horarios y los carga de forma idempotente. La clave
única de ubicación y fecha evita duplicados. `ml_features.py` ordena las fechas,
descarta pares no consecutivos y genera hora cíclica y día de semana. El objetivo
es el PM2.5 de la hora siguiente.

## 3. Entrenamiento y evaluación

`train_model.py` reserva el último 20 % como prueba. Esto reproduce el escenario
real de entrenar con el pasado y predecir el futuro. Se compara Random Forest con
persistencia y se guardan MAE, RMSE y R². La semilla fija permite repetir el
resultado con los mismos datos y versiones.

Resultado de la validación ejecutada el 30 de noviembre de 2026:

| Métrica | Resultado |
|---|---:|
| Filas de entrenamiento | 1743 |
| Filas de prueba | 436 |
| MAE del modelo | 2.764 µg/m³ |
| RMSE del modelo | 4.122 µg/m³ |
| R² | 0.920 |
| MAE del baseline | 3.367 µg/m³ |

En esta ejecución el modelo redujo el MAE aproximadamente 17.9 % frente al
baseline de persistencia. Esta evidencia corresponde al conjunto temporal de
prueba y no garantiza el mismo desempeño ante cambios de ciudad o distribución.

Evidencia:

```powershell
docker compose logs trainer
docker compose exec database mysql -uaire_user -p aire -e `
  "SELECT * FROM ejecuciones_modelo ORDER BY entrenado_en DESC LIMIT 1"
```

## 4. Versionado y despliegue

Cada entrenamiento recibe una versión UTC. El artefacto y sus estadísticas de
referencia se almacenan en `model_data`; los metadatos se guardan en MySQL.
FastAPI carga el artefacto y expone `/health` y `/predict/latest`.

## 5. Monitoreo

Cada inferencia persiste la entrada temporal, versión, predicción y una medida de
deriva. La deriva es el máximo valor z absoluto respecto a las medias y
desviaciones del entrenamiento; valores iguales o mayores que tres generan alerta.
El dashboard muestra versión, MAE, baseline y estado de deriva.

Evidencia:

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod -Method Post http://localhost:8000/predict/latest
docker compose exec database mysql -uaire_user -p aire -e `
  "SELECT * FROM predicciones_pm25 ORDER BY creado_en DESC LIMIT 5"
```

## 6. Automatización y mantenimiento

`.github/workflows/ci.yml` valida cada cambio. Para reentrenar se ejecuta
`docker compose run --rm trainer` y se reinicia `model-api`. Una evolución futura
debe programar este paso y evaluar el modelo candidato antes de promoverlo.

## Limitaciones

- Open-Meteo entrega estimaciones de modelos atmosféricos, no sensores propios.
- La asociación observada no implica causalidad.
- El monitoreo de deriva por z-score es una señal inicial, no una prueba formal.
- El modelo debe reevaluarse al cambiar ciudad, API o distribución de datos.
