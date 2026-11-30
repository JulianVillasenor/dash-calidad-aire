# De datos atmosféricos a una solución MLOps reproducible

## Introducción

La calidad del aire cambia durante el día y una gráfica retrospectiva no siempre
permite anticipar esos cambios. Este proyecto construye un flujo reproducible que
obtiene información de Open-Meteo, predice PM2.5 una hora adelante y despliega el
resultado con Docker, FastAPI, MySQL y Dash.

## Problema y objetivo

El problema se plantea como regresión temporal. La variable objetivo es PM2.5 de
la siguiente hora y la métrica principal es MAE. Se utiliza un baseline de
persistencia para comprobar si el modelo aporta más valor que repetir el último
valor observado.

## Arquitectura

Describir aquí los seis servicios de Compose e insertar una captura del dashboard
y un diagrama de la arquitectura.

## Datos y preparación

Explicar la API, las variables, la carga idempotente, el control de huecos, la
codificación cíclica de la hora y la separación temporal.

## Entrenamiento y evaluación

La ejecución final utilizó 1743 pares horarios para entrenamiento y 436 para
prueba. El modelo obtuvo MAE de 2.764 µg/m³, RMSE de 4.122 µg/m³ y R² de 0.920.
El baseline obtuvo MAE de 3.367 µg/m³; por tanto, el modelo redujo el error absoluto
medio cerca de 17.9 %. El resultado describe este periodo y no prueba causalidad ni
garantiza desempeño futuro bajo otra distribución.

## Despliegue y monitoreo

Mostrar `/docs`, `/health`, una respuesta de `/predict/latest` y el registro en
MySQL. Explicar el monitoreo de deriva y sus limitaciones.

## Reproducibilidad y CI

Mostrar los comandos de clonación y Docker, así como una captura de GitHub Actions
en estado exitoso.

## Conclusiones

Resumir el valor del flujo completo, las limitaciones y los siguientes pasos:
reentrenamiento programado, validación de candidatos y monitoreo con más historial.
