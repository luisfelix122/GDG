-- ==========================================
-- GoogleSpaAgent Schema - Business Rules Support
-- ==========================================

-- Initial Cleanup (Optional: Be careful if you have production data)
DROP TABLE IF EXISTS reglas_bloqueo CASCADE;
DROP TABLE IF EXISTS citas CASCADE;
DROP TABLE IF EXISTS sede_servicios CASCADE;
DROP TABLE IF EXISTS horarios_sede CASCADE;
DROP TABLE IF EXISTS servicios CASCADE;
DROP TABLE IF EXISTS sedes CASCADE;

-- 1. Sedes Table (Locations)
CREATE TABLE sedes (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL, -- e.g., 'Santa Isabel', 'Loreto', 'Mercado Modelo'
    direccion VARCHAR(255),
    admite_reservas BOOLEAN DEFAULT TRUE -- FALSE for Mercado Modelo
);

-- 2. Services Table
CREATE TABLE servicios (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    categoria VARCHAR(50) NOT NULL, -- 'CABELLO', 'UÑAS', 'MAQUILLAJE', 'PEINADO', 'PROMO'
    precio_base DECIMAL(10, 2) NOT NULL,
    precio_variable BOOLEAN DEFAULT FALSE, -- TRUE if price is "starting from"
    duracion_min INT DEFAULT 60,
    deposito_requerido DECIMAL(10, 2) DEFAULT 10.00 -- 10.00 general, 40.00 for Makeup/Hairstyling
);

-- 3. Operating Hours Table per Sede
-- Defines opening hours (e.g., 9:30 to 20:30)
CREATE TABLE horarios_sede (
    id SERIAL PRIMARY KEY,
    sede_id INT REFERENCES sedes(id) ON DELETE CASCADE,
    dia_semana INT NOT NULL, -- 0=Sunday, 1=Monday, ..., 6=Saturday
    apertura TIME DEFAULT '09:30:00',
    cierre TIME DEFAULT '20:30:00',
    es_laborable BOOLEAN DEFAULT TRUE,
    UNIQUE (sede_id, dia_semana)
);

-- 4. Sede-Service Junction Table (Fine-grained config)
CREATE TABLE sede_servicios (
    id SERIAL PRIMARY KEY,
    sede_id INT REFERENCES sedes(id) ON DELETE CASCADE,
    servicio_id INT REFERENCES servicios(id) ON DELETE CASCADE,
    precio_actual DECIMAL(10, 2), -- Optional override price (though PDF implies uniformity)
    activo BOOLEAN DEFAULT TRUE, -- If the service is offered at this location
    permite_reserva BOOLEAN DEFAULT TRUE, -- FALSE for haircuts in Loreto
    capacidad_simultanea INT DEFAULT 1, -- To control concurrency (e.g., "Max 2 hairstyles at once")
    UNIQUE (sede_id, servicio_id)
);

-- 5. Appointments Table
CREATE TABLE citas (
    id SERIAL PRIMARY KEY,
    sede_id INT REFERENCES sedes(id),
    servicio_id INT REFERENCES servicios(id),
    cliente_telefono VARCHAR(20) NOT NULL,
    cliente_nombre VARCHAR(100) NOT NULL,
    fecha DATE NOT NULL,
    hora TIME NOT NULL,
    estado VARCHAR(20) DEFAULT 'CONFIRMED', -- 'CONFIRMED', 'CANCELLED', 'COMPLETED'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    modified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Basic constraint to avoid exact duplicates
ALTER TABLE citas ADD CONSTRAINT unique_cita_slot UNIQUE (sede_id, fecha, hora, servicio_id, estado);

-- 6. Specific Blocking Rules Table
-- For complex rules like "No Hair services on Sundays at Santa Isabel"
CREATE TABLE reglas_bloqueo (
    id SERIAL PRIMARY KEY,
    sede_id INT REFERENCES sedes(id),
    categoria_bloqueada VARCHAR(50), -- e.g., 'CABELLO'
    dia_semana INT, -- 0=Sunday
    mensaje_error VARCHAR(255) -- e.g., "We do not provide hair services on Sundays at Santa Isabel"
);

-- 7. Chat History Table
CREATE TABLE IF NOT EXISTS historial_chat (
    id SERIAL PRIMARY KEY,
    id_sesion VARCHAR(50) NOT NULL,    -- Client phone number / Session ID
    rol VARCHAR(20) NOT NULL,          -- 'user', 'assistant', 'system'
    nombre_agente VARCHAR(50),         -- e.g., 'root_agent', 'hair_agent', 'payment_validator'
    tipo_mensaje VARCHAR(20) DEFAULT 'text', -- 'text', 'image', 'system_event'
    contenido TEXT,                    -- The actual message content
    metadatos JSONB DEFAULT '{}',      -- Extra data (e.g., confidence, media_ids)
    fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for fast retrieval by session and date
CREATE INDEX idx_historial_sesion ON historial_chat(id_sesion);
CREATE INDEX idx_historial_fecha ON historial_chat(fecha_creacion);