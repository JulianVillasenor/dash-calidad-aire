# Monitor de calidad del aire con Docker

Obtiene información horaria de contaminación atmosférica,
la conserva en MySQL y permite explorarla en un dashboard. La fuente externa es la
[API Air Quality de Open-Meteo](https://open-meteo.com/en/docs/air-quality-api), que
no requiere clave para este uso de demostración.

## Problema que atiende

La concentración de partículas y gases cambia durante el día. Consultar los datos
en bruto dificulta identificar tendencias. Este proyecto automatiza la captura y
presenta valores recientes, promedios, máximos y series temporales para una ciudad.

## Arquitectura

```text
Open-Meteo (Internet)
        │ HTTP/JSON
        ▼
┌─────────────────┐       SQL        ┌──────────────────┐
│ api             │ ───────────────► │ database         │
│ Ubuntu + Python │                  │ MySQL 8.4        │
└─────────────────┘                  └────────┬─────────┘
                                             │ SQL
                                             ▼
                                    ┌──────────────────┐
Usuario ◄── http://localhost:8050 ──│ dash             │
                                    │ Dash/Plotly      │
                                    └──────────────────┘
```

- `api`: contenedor Ubuntu 24.04 que consulta Open-Meteo al arrancar y después
  cada 15 minutos (configurable).
- `database`: persiste los datos en el volumen `air_quality_data`.
- `dash`: consulta únicamente MySQL; no depende directamente de la API externa.
- Compose crea una red privada. Solo el puerto 8050 se publica en el host.

## Modelo de datos

La tabla `mediciones_aire` guarda ubicación, coordenadas, fecha/hora UTC, PM2.5,
PM10, ozono, dióxido de nitrógeno, monóxido de carbono e índice europeo de calidad
del aire. La combinación `(ubicacion, fecha_hora)` es única: consultas repetidas
actualizan el registro en lugar de duplicarlo. `consultado_en` permite verificar
cuándo se actualizó desde la API.

## Ejecución

Requisitos: Docker Desktop o Docker Engine con Compose v2 y acceso a Internet.

```powershell
Copy-Item .env.example .env   # omitir si .env ya existe
docker compose up -d --build
docker compose ps
```

Abrir <http://localhost:8050>. La primera captura normalmente aparece pocos
segundos después de que MySQL queda saludable. El dashboard se refresca cada minuto.

La ubicación se cambia en `.env` mediante `LATITUDE`, `LONGITUDE` y
`LOCATION_NAME`. Después se recrean los servicios:

```powershell
docker compose up -d --force-recreate api dash
```

## Demostración del flujo completo

1. Mostrar que los tres contenedores están activos:

   ```powershell
   docker compose ps
   ```

2. Mostrar la respuesta/captura de la API en los logs:

   ```powershell
   docker compose logs --tail 20 api
   ```

3. Comprobar almacenamiento real en MySQL:

   ```powershell
   docker compose exec database mysql -uaire_user -p aire
   ```

   Usar `MYSQL_PASSWORD` de `.env` y ejecutar:

   ```sql
   SELECT COUNT(*) AS registros, MIN(fecha_hora), MAX(fecha_hora)
   FROM mediciones_aire;

   SELECT fecha_hora, pm2_5, pm10, ozono, indice_aire_europeo
   FROM mediciones_aire ORDER BY fecha_hora DESC LIMIT 5;
   ```

4. Abrir el dashboard y cambiar contaminante y periodo. Las tarjetas y la gráfica
   se recalculan con los registros recuperados de MySQL.

## Comandos docker
| Comando |	Función |
docker compose ps	 | Ver los contenedores y sus estados.
docker compose stop	| Detener los servicios sin eliminarlos.
docker compose start |	Volver a iniciar los contenedores.
docker compose down	| Eliminar contenedores y red, conservando los datos del volumen.
docker compose logs -f api |	Observar la actividad del recolector.
## Operación y solución de problemas

```powershell
docker compose logs -f api
docker compose logs -f dash
docker compose logs -f database
docker compose restart api
docker compose down             # conserva mysql_data
docker compose down -v          # elimina también los datos; acción irreversible
```

- Si el puerto 8050 está ocupado, cambiar en `compose.yaml` el mapeo a
  `127.0.0.1:8051:8050` y abrir el puerto 8051.
- Si se modificó `mysql/01-init.sql` después del primer inicio, MySQL no lo ejecuta
  otra vez porque el volumen ya existe. Para una demo nueva se puede usar
  `docker compose down -v` y volver a levantar, sabiendo que borra la base.
- Ante una caída de Internet, el recolector registra el error y reintenta en el
  siguiente ciclo; los datos existentes siguen visibles.
- `.env` contiene contraseñas locales de demostración y no debe publicarse.

## Archivos principales

- `compose.yaml`: definición y comunicación de los tres servicios.
- `Dockerfile.api`: imagen Ubuntu del recolector externo.
- `collector.py`: consumo de la API y carga idempotente.
- `mysql/01-init.sql`: esquema inicial.
- `app.py`: consulta de MySQL y visualización interactiva.

## Extensión de Ciencia de Datos y MLOps

El objetivo analítico es **predecir la concentración de PM2.5 de la siguiente
hora**. El modelo utiliza el valor actual de PM2.5, los demás contaminantes y
características cíclicas de hora y día de la semana. El conjunto se divide en
orden cronológico: 80 % para entrenamiento y 20 % para prueba, evitando mezclar
observaciones futuras en el entrenamiento.

La solución compara un `RandomForestRegressor` reproducible (`random_state=42`)
contra un baseline de persistencia. Se registran MAE, RMSE, R², tamaño de los
conjuntos y versión del modelo. El artefacto se almacena en el volumen Docker
`model_data`.

### Servicios

| Servicio | Función |
|---|---|
| `database` | MySQL con mediciones, ejecuciones y predicciones. |
| `migrate` | Aplica el esquema de forma idempotente. |
| `api` | Obtiene hasta 90 días de datos desde Open-Meteo. |
| `trainer` | Prepara datos, entrena, evalúa y versiona el modelo. |
| `model-api` | Despliega inferencias mediante FastAPI. |
| `dash` | Visualiza datos, predicción, métricas y deriva. |

### Ejecución reproducible

```powershell
git clone https://github.com/JulianVillasenor/dash-calidad-aire.git
cd dash-calidad-aire
Copy-Item .env.example .env
# Editar las dos contraseñas de .env
docker compose up -d --build
docker compose ps
```

- Dashboard: <http://localhost:8050>
- API del modelo: <http://localhost:8000/docs>
- Salud y versión: <http://localhost:8000/health>

Para generar una inferencia manual:

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/predict/latest
```

Para reentrenar con los datos acumulados:

```powershell
docker compose run --rm trainer
docker compose restart model-api dash
```

### Pruebas y automatización

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-ml.txt -r requirements-dev.txt
pytest -q
```

GitHub Actions ejecuta compilación, pruebas, validación de Compose y construcción
de las imágenes en cada `push` a `main` y pull request.

### Etapas de MLOps aplicadas

1. **Ingesta y validación:** consulta periódica, timeout, claves únicas y rechazo
   de respuestas vacías.
2. **Preparación:** orden cronológico, eliminación de duplicados, control de huecos
   y variables temporales reproducibles.
3. **Entrenamiento:** script no interactivo, semilla fija y configuración externa.
4. **Evaluación:** partición temporal, MAE, RMSE, R² y baseline.
5. **Versionado:** identificador UTC, métricas JSON y registro en MySQL.
6. **Despliegue:** API FastAPI y artefacto compartido de solo lectura.
7. **Monitoreo:** salud, versión, predicciones persistidas y alerta de deriva.
8. **CI:** pruebas y construcción automática en GitHub Actions.

Las evidencias están en [`docs/MLOPS.md`](docs/MLOPS.md). El desarrollo completo,
la metodología, los resultados y la aplicación de las etapas de MLOps se describen
en el artículo técnico
[De datos atmosféricos a una solución MLOps reproducible](https://medium.com/@julianvillaseno/de-datos-atmosf%C3%A9ricos-a-una-soluci%C3%B3n-mlops-reproducible-d0fa21c242ba?sharedUserId=julianvillaseno),
publicado en Medium.
