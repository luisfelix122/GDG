# Prompt de Ingestión para GoogleSpaAgent

**Instrucción:**
Actúa como un DBA experto y Data Engineer. Tu tarea es extraer información estructurada del archivo PDF "Lista de precios.pdf" (y "Reglas del negocio.pdf" si aplica) y generar un script SQL para poblar la base de datos de PostgreSQL de GoogleSpaAgent.

**Contexto del Esquema de Base de Datos:**
Aquí está el DDL de las tablas relevantes:

```sql
CREATE TABLE sedes (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL -- Ej: 'Santa Isabel', 'Magdalena'
);

CREATE TABLE servicios (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    precio_base DECIMAL(10, 2) NOT NULL,
    precio_variable BOOLEAN DEFAULT FALSE, -- TRUE si dice "desde", "evaluación", o depende del largo
    duracion_min INT NOT NULL -- Asume 60 si no se especifica
);

CREATE TABLE reglas_bloqueo (
    id SERIAL PRIMARY KEY,
    sede_id INT,
    servicio_name_pattern VARCHAR(100),
    dia_semana INT -- 0=Lunes, ... 6=Domingo (Ajustar según estándar ISO o US)
);
```

**Tu Tarea:**
1. Analiza el PDF adjunto. Identifica todos los servicios, sus precios y si varían.
2. Identifica las sedes mencionadas.
3. Genera sentencias `INSERT INTO` válidas.
4. Para servicios como "Laceados" o "Tintes" donde el precio no es fijo (ej. "desde 50"), pon `50` en `precio_base` y `TRUE` en `precio_variable`.
5. Si encuentras reglas de horarios (ej. "Domingos no atendemos X"), genera los inserts para `reglas_bloqueo`.

**Output Esperado:**
Un bloque de código SQL conteniendo todos los INSERTs necesarios.
Ejemplo:
```sql
INSERT INTO sedes (nombre) VALUES ('Santa Isabel'), ('Magdalena');
INSERT INTO servicios (nombre, precio_base, precio_variable, duracion_min) VALUES 
('Corte Mujer', 30.00, FALSE, 45),
('Laceado Brasileño', 150.00, TRUE, 120);
```
