# De datos atmosféricos a una solución MLOps reproducible: predicción de PM2.5 con Docker, FastAPI y Dash

## Introducción

La calidad del aire cambia durante el día y una gráfica retrospectiva no siempre
permite anticipar esos cambios. Este proyecto construye un flujo reproducible que
obtiene información de Open-Meteo, predice PM2.5 una hora adelante y despliega el
resultado con Docker, FastAPI, MySQL y Dash.

El objetivo no fue desarrollar únicamente un modelo en una libreta, sino convertir
el experimento en una solución que otra persona pueda construir, ejecutar, evaluar
y mantener. Para ello se incorporaron adquisición automática de datos,
persistencia, entrenamiento reproducible, comparación contra un modelo base,
versionado, una API de inferencia, monitoreo y pruebas automatizadas.

La solución se desarrolló como proyecto final de Ciencia de Datos y sus
Metodologías. Su código está organizado en componentes independientes y todos los
servicios se ejecutan mediante Docker Compose.

## Problema y objetivo

El problema se plantea como regresión temporal. La variable objetivo es PM2.5 de
la siguiente hora y la métrica principal es MAE. Se utiliza un baseline de
persistencia para comprobar si el modelo aporta más valor que repetir el último
valor observado.

Las partículas PM2.5 tienen un diámetro inferior a 2.5 micrómetros. Su
concentración puede variar de una hora a otra, por lo que una predicción a corto
plazo resulta útil para identificar tendencias y apoyar sistemas de alerta o
exploración ambiental.

La pregunta que guía el proyecto es la siguiente:

> ¿Es posible estimar el PM2.5 de la próxima hora utilizando las condiciones
> atmosféricas disponibles en la hora actual?

El sistema usa PM2.5 actual, PM10, ozono, dióxido de nitrógeno, monóxido de
carbono, índice europeo de calidad del aire, hora del día y día de la semana. No se
interpreta esta relación como causal: el objetivo es obtener una estimación
predictiva bajo las condiciones representadas por los datos.

## Arquitectura

La aplicación se divide en seis servicios coordinados mediante Docker Compose:

1. **database:** instancia MySQL 8.4 que conserva mediciones, ejecuciones del
   modelo y predicciones. Los datos sobreviven al reinicio de los contenedores
   gracias a un volumen persistente.
2. **migrate:** aplica el esquema SQL de forma idempotente. Esto permite actualizar
   una instalación existente sin borrar sus datos.
3. **api:** contenedor Ubuntu que consulta periódicamente la API Air Quality de
   Open-Meteo. La carga usa una clave única de ubicación y fecha para actualizar
   registros existentes en lugar de duplicarlos.
4. **trainer:** prepara los datos, entrena el modelo, calcula métricas y guarda un
   artefacto versionado.
5. **model-api:** servicio FastAPI que carga el artefacto entrenado, produce la
   predicción de la siguiente hora y registra el resultado en MySQL.
6. **dash:** aplicación Dash y Plotly que muestra series históricas, métricas del
   modelo, predicción reciente y estado de deriva.

El flujo completo es:

```text
Open-Meteo → Recolector → MySQL → Entrenamiento → Modelo versionado
                              └──────────────→ FastAPI → Predicción
                                                    ↓
                                               Dashboard
```

La base de datos y el artefacto del modelo usan volúmenes separados. Solo se
publican los puertos 8050 para Dash y 8000 para FastAPI; MySQL permanece dentro de
la red privada de Compose.

## Datos y preparación

Open-Meteo proporciona información horaria mediante una API HTTP que no requiere
una clave para esta demostración. El recolector solicita hasta 90 días y almacena
PM2.5, PM10, ozono, dióxido de nitrógeno, monóxido de carbono e índice europeo de
calidad del aire para Ciudad de México.

Durante la ejecución final se obtuvieron **2,184 registros horarios**. Antes del
entrenamiento se aplicaron los siguientes pasos:

- conversión de fechas a UTC;
- ordenamiento cronológico;
- eliminación de fechas duplicadas;
- descarte de filas con valores necesarios ausentes;
- validación de que cada objetivo corresponda exactamente a la hora siguiente;
- creación de seno y coseno de la hora para representar su naturaleza cíclica;
- incorporación del día de la semana;
- desplazamiento de PM2.5 una posición para formar el objetivo futuro.

El control de continuidad es importante. Si existen dos registros separados por
más de una hora, el sistema no los convierte artificialmente en un par de
entrenamiento consecutivo.

La partición tampoco se realiza aleatoriamente. El primer 80 % se utiliza para
entrenamiento y el 20 % final para prueba. De esta forma el modelo aprende del
pasado y se evalúa sobre un periodo posterior, reproduciendo mejor el uso real y
evitando fuga de información temporal.

## Entrenamiento y evaluación

La ejecución final utilizó 1743 pares horarios para entrenamiento y 436 para
prueba. El modelo obtuvo MAE de 2.764 µg/m³, RMSE de 4.122 µg/m³ y R² de 0.920.
El baseline obtuvo MAE de 3.367 µg/m³; por tanto, el modelo redujo el error absoluto
medio cerca de 17.9 %. El resultado describe este periodo y no prueba causalidad ni
garantiza desempeño futuro bajo otra distribución.

El algoritmo seleccionado fue `RandomForestRegressor`, con 250 árboles,
`min_samples_leaf=2` y `random_state=42`. La semilla fija y el entrenamiento en un
solo hilo reducen variaciones entre ejecuciones con los mismos datos y versiones.

Las métricas empleadas fueron:

- **MAE:** error absoluto medio en la unidad original, µg/m³.
- **RMSE:** penaliza con mayor intensidad los errores grandes.
- **R²:** proporción de variabilidad explicada dentro del conjunto de prueba.
- **MAE del baseline:** error de suponer que el siguiente valor será igual al
  actual.

| Métrica | Resultado |
|---|---:|
| Registros obtenidos | 2,184 |
| Filas de entrenamiento | 1,743 |
| Filas de prueba | 436 |
| MAE del modelo | 2.764 µg/m³ |
| RMSE del modelo | 4.122 µg/m³ |
| R² | 0.920 |
| MAE del baseline | 3.367 µg/m³ |
| Reducción del MAE | 17.9 % |

Comparar contra el baseline evita presentar una métrica aislada sin contexto. En
esta ejecución, el modelo sí aportó una mejora frente a conservar el último valor,
aunque será necesario reevaluarlo cuando cambie la ciudad o la distribución.

## Despliegue y monitoreo

Cada entrenamiento genera una versión basada en la fecha y hora UTC. El artefacto
incluye el modelo, nombres de características, métricas y estadísticas de
referencia. Los metadatos también se registran en la tabla
`ejecuciones_modelo`.

FastAPI expone dos rutas principales:

- `GET /health`: informa si el artefacto está disponible y devuelve su versión.
- `POST /predict/latest`: busca la observación más reciente, genera la predicción
  de la siguiente hora y la guarda en `predicciones_pm25`.

Una respuesta real del servicio tuvo el siguiente formato simplificado:

```json
{
  "version_modelo": "pm25-20261130T192545Z",
  "pm2_5_actual": 15.6,
  "pm2_5_predicho": 14.837,
  "deriva_max_z": 1.553,
  "estado_deriva": "normal"
}
```

El monitoreo compara cada característica reciente con la media y desviación
estándar del entrenamiento. Se calcula el valor z absoluto máximo y se genera una
alerta si alcanza tres. Este mecanismo es deliberadamente sencillo: sirve como
señal temprana de observaciones fuera del rango habitual, pero no reemplaza un
análisis formal de deriva ni la evaluación posterior cuando se conoce el valor
real.

El dashboard integra esta información. Además de las series de contaminantes,
muestra PM2.5 predicho, MAE de validación, error del baseline, versión y estado de
deriva. La predicción aparece como un marcador diferenciado en la gráfica.

## Reproducibilidad y CI

El proyecto puede reproducirse con Docker Desktop o Docker Engine y Compose v2:

```powershell
git clone https://github.com/JulianVillasenor/dash-calidad-aire.git
cd dash-calidad-aire
Copy-Item .env.example .env
docker compose up -d --build
```

Después del arranque, el dashboard se encuentra en `localhost:8050` y la
documentación interactiva de FastAPI en `localhost:8000/docs`.

La automatización de integración continua está definida con GitHub Actions. Cada
cambio dirigido a la rama principal ejecuta:

1. instalación de dependencias;
2. compilación de los módulos Python;
3. pruebas con `pytest`;
4. validación de `compose.yaml`;
5. construcción de las imágenes Docker.

La suite actual contiene cuatro pruebas para verificar la creación del objetivo,
el descarte de huecos temporales, la reproducibilidad de las métricas y el
contrato de características de inferencia. La ejecución local final produjo
**4 pruebas aprobadas**.

Las credenciales se mantienen en `.env`, que está excluido del repositorio. El
archivo `.env.example` solo contiene valores que deben sustituirse antes de usar
el proyecto.

## Aplicación explícita de MLOps

El ciclo implementado puede resumirse de la siguiente manera:

- **Definición:** predicción de PM2.5 a una hora con MAE como métrica principal.
- **Ingesta:** consulta periódica y carga idempotente desde una API externa.
- **Validación y preparación:** tipos, fechas, nulos, duplicados, continuidad y
  características temporales.
- **Entrenamiento:** proceso no interactivo con semilla y parámetros definidos.
- **Evaluación:** prueba temporal y comparación contra baseline.
- **Versionado:** artefacto, métricas JSON y ejecución registrada en MySQL.
- **Despliegue:** servicio FastAPI dentro de Docker.
- **Monitoreo:** salud, versión, historial de inferencias y alerta de deriva.
- **Automatización:** pruebas y construcción mediante CI.

Este diseño transforma un análisis experimental en una aplicación organizada que
puede ser ejecutada y revisada por terceros.

## Conclusiones

El proyecto demuestra que el valor de una solución de Ciencia de Datos no depende
solo del algoritmo. La adquisición confiable, el esquema de datos, la evaluación
temporal, el baseline, el despliegue y el monitoreo son necesarios para convertir
un modelo en un sistema utilizable.

En el periodo evaluado, Random Forest consiguió un MAE de 2.764 µg/m³ y mejoró
aproximadamente 17.9 % al baseline de persistencia. El modelo está desplegado,
versionado y conectado a una interfaz que permite inspeccionar tanto datos como
evidencias operativas.

Existen limitaciones importantes. Open-Meteo proporciona estimaciones de modelos
atmosféricos y no mediciones de sensores propios; la relación entre variables no
es causal; y el monitoreo por z-score solo constituye una primera aproximación.
Además, el desempeño debe volver a evaluarse cuando cambien la ubicación o la
distribución de entrada.

Como trabajo futuro se propone programar el reentrenamiento, comparar más
algoritmos mediante validación temporal, promover un modelo candidato únicamente
si supera al vigente, calcular el error real cuando llegue la observación objetivo
y utilizar métodos de deriva más completos.

El resultado final es una base reproducible y extensible que recorre el ciclo
completo: desde la obtención de datos hasta la inferencia desplegada y monitoreada.

## Recursos

- Código fuente: <https://github.com/JulianVillasenor/dash-calidad-aire>
- Open-Meteo Air Quality API: <https://open-meteo.com/en/docs/air-quality-api>
- Docker Compose: <https://docs.docker.com/compose/>
- FastAPI: <https://fastapi.tiangolo.com/>
- Dash: <https://dash.plotly.com/>
