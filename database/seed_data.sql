-- Clean existing data
TRUNCATE citas, sede_servicios, horarios_sede, reglas_bloqueo, servicios, sedes RESTART IDENTITY CASCADE;

-- 1. Insert Sedes
INSERT INTO sedes (nombre, direccion, admite_reservas) VALUES 
('Santa Isabel', ' Urb. Santa Isabel, Calle San Miguel 191 – 
Piura (frente al parque)', TRUE),
('Av. Loreto', 'Av. Loreto 674. Piura (frente al Hotel Costa 
del Sol)', TRUE),
('Mercado Modelo', 'Mercado de Piura', FALSE);

-- 2. Insert Servicios
INSERT INTO servicios (nombre, precio_base, duracion_min, categoria) VALUES 
('Laceado Orgánico', 200.0, 120, 'CABELLO'),
('Laceado Japonés', 200.0, 120, 'CABELLO'),
('Botox Capilar', 150.0, 90, 'CABELLO'),
('Corte de Cabello', 30.0, 45, 'CABELLO'),
('Tinturación', 80.0, 90, 'CABELLO'),
('Peinado Profesional', 50.0, 60, 'CABELLO'),

('Maquillaje Profesional', 90.0, 60, 'MAQUILLAJE'),

('Uñas Acrílicas', 80.0, 90, 'UÑAS'),
('Uñas Soft Gel', 80.0, 90, 'UÑAS'),
('Manicure Clásica', 20.0, 45, 'UÑAS'),
('Pedicure Clásica', 30.0, 45, 'UÑAS'),
('Pedicure Gel Color', 50.0, 60, 'UÑAS'),

('Laminado de Cejas', 50.0, 45, 'CEJAS_PESTAÑAS'),
('Perfilado de Cejas', 20.0, 30, 'CEJAS_PESTAÑAS'),
('Pestañas Postizas', 30.0, 30, 'CEJAS_PESTAÑAS'),
('Pestañas Efecto Extensiones', 35.0, 60, 'CEJAS_PESTAÑAS'),
('Lifting de Pestañas', 60.0, 60, 'CEJAS_PESTAÑAS'),

('Desmanchamiento Facial', 120.0, 60, 'FACIAL'),
('Dermaplaning', 120.0, 60, 'FACIAL'),

('Pack 1 (Planchado+Laminado+Perfilado+Mani+Pedi)', 59.99, 120, 'PACKS'),
('Pack 2 (Planchado+Trenza+Mani+Pedi)', 59.99, 120, 'PACKS'),
('Pack 3 (Maquillaje+Planchado+Pestañas)', 99.99, 120, 'PACKS'),
('Pack 4 (Peinado+Maquillaje+Pestañas+Perfilado)', 159.99, 150, 'PACKS'),
('Pack 5 (Maquillaje+Planchado+Pestañas+Laminado+Uñas+Pedi)', 209.99, 180, 'PACKS'),
('Pack 6 (Tinte+Maquillaje+Peinado+Uñas+Pedi+...)', 449.99, 240, 'PACKS'),

('Asesoría Personalizada', 0.0, 10, 'OTROS');

-- 3. Insert Horarios (All sedes, Mon-Sun 9:30-20:30)
-- 0=Sunday, 1-6=Mon-Sat
INSERT INTO horarios_sede (sede_id, dia_semana, apertura, cierre)
SELECT s.id, d.day, '09:30', '20:30'
FROM sedes s
CROSS JOIN (VALUES (0), (1), (2), (3), (4), (5), (6)) AS d(day);

-- 4. Insert Sede Servicios
-- A. Santa Isabel: All except Corte & Tinturación. Reservation=TRUE.
INSERT INTO sede_servicios (sede_id, servicio_id, permite_reserva, capacidad_simultanea)
SELECT s.id, svc.id, TRUE, 2
FROM sedes s, servicios svc
WHERE s.nombre = 'Santa Isabel' 
AND svc.nombre NOT IN ('Corte de Cabello', 'Tinturación');

-- B. Mercado Modelo: All services. Reservation=FALSE.
INSERT INTO sede_servicios (sede_id, servicio_id, permite_reserva, capacidad_simultanea)
SELECT s.id, svc.id, FALSE, 2
FROM sedes s, servicios svc
WHERE s.nombre = 'Mercado Modelo';

-- C. Av. Loreto: All services. Reservation=TRUE only for specific services.
INSERT INTO sede_servicios (sede_id, servicio_id, permite_reserva, capacidad_simultanea)
SELECT s.id, svc.id, 
    CASE 
        WHEN svc.nombre IN ('Maquillaje Profesional', 'Peinado Profesional') THEN TRUE 
        ELSE FALSE 
    END, 
    2
FROM sedes s, servicios svc
WHERE s.nombre = 'Av. Loreto';

-- 5. Blocking Rules
-- Santa Isabel blocks Hair on Sundays
INSERT INTO reglas_bloqueo (sede_id, dia_semana, categoria_bloqueada, mensaje_error)
SELECT id, 0, 'CABELLO', 'Los domingos no realizamos servicios de Cabello en Santa Isabel.'
FROM sedes 
WHERE nombre = 'Santa Isabel';
