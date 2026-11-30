USE aire;

CREATE TABLE IF NOT EXISTS mediciones_aire (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    ubicacion VARCHAR(120) NOT NULL,
    latitud DECIMAL(9,6) NOT NULL,
    longitud DECIMAL(9,6) NOT NULL,
    fecha_hora DATETIME NOT NULL COMMENT 'Fecha y hora UTC',
    pm2_5 DOUBLE NULL COMMENT 'Particulas menores a 2.5 um, ug/m3',
    pm10 DOUBLE NULL COMMENT 'Particulas menores a 10 um, ug/m3',
    ozono DOUBLE NULL COMMENT 'O3, ug/m3',
    dioxido_nitrogeno DOUBLE NULL COMMENT 'NO2, ug/m3',
    monoxido_carbono DOUBLE NULL COMMENT 'CO, ug/m3',
    indice_aire_europeo DOUBLE NULL COMMENT 'European AQI',
    consultado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_ubicacion_fecha (ubicacion, fecha_hora),
    INDEX idx_fecha_hora (fecha_hora)
);

CREATE TABLE IF NOT EXISTS ejecuciones_modelo (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version_modelo VARCHAR(80) NOT NULL,
    entrenado_en DATETIME NOT NULL,
    filas_entrenamiento INT NOT NULL,
    filas_prueba INT NOT NULL,
    mae_modelo DOUBLE NOT NULL,
    rmse_modelo DOUBLE NOT NULL,
    r2_modelo DOUBLE NULL,
    mae_baseline DOUBLE NOT NULL,
    ruta_artefacto VARCHAR(255) NOT NULL,
    UNIQUE KEY uq_version_modelo (version_modelo),
    INDEX idx_entrenado_en (entrenado_en)
);

CREATE TABLE IF NOT EXISTS predicciones_pm25 (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version_modelo VARCHAR(80) NOT NULL,
    fecha_origen DATETIME NOT NULL,
    fecha_objetivo DATETIME NOT NULL,
    pm2_5_actual DOUBLE NOT NULL,
    pm2_5_predicho DOUBLE NOT NULL,
    deriva_max_z DOUBLE NULL,
    creado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_version_objetivo (version_modelo, fecha_objetivo),
    INDEX idx_fecha_objetivo (fecha_objetivo)
);
