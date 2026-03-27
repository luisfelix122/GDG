import sys
import os
import logging

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from tools.db_tools import execute_update, execute_query

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("DB_SEED")

def seed_data():
    logger.info("Starting database seeding...")

    # 1. Sedes
    sedes = [
        ("Santa Isabel", "Av. Santa Isabel 123"),
        ("Villa Club", "Av. Villa Club 456")
    ]
    
    for nombre, direccion in sedes:
        exists = execute_query("SELECT id FROM sedes WHERE nombre = %s", (nombre,))
        if not exists:
            logger.info(f"Inserting Sede: {nombre}")
            execute_update("INSERT INTO sedes (nombre, direccion) VALUES (%s, %s)", (nombre, direccion))
        else:
            logger.info(f"Sede already exists: {nombre}")

    # 2. Servicios
    # Based on "Lista de precios.pdf" extraction
    servicios = [
        ("Manicure", 15.00, True, 45), # Manicure Clasica
        ("Manicure O.P.I", 20.00, True, 45),
        ("Manigel", 40.00, True, 60),
        ("Pedicure", 30.00, True, 60),
        ("Pedigel", 55.00, True, 60),
        ("Uñas Acrílicas", 80.00, True, 90), # Inferred from "desde S/.80" (Manicure + Pedicure context, checking raw)
        # Actually list says: "Manicure + pedicure gel color OPI desde S/.80"
        # "Servicios de uñas...". Let's add variations the user asked for.
        ("Uñas", 40.00, True, 60), # Generic
        ("Manicura", 15.00, True, 45), # Synonym
        ("Maquillaje", 70.00, True, 60),
        ("Peluquería", 50.00, True, 60),
        ("Corte de cabello", 30.00, True, 30)
    ]

    for nombre, precio, variable, duracion in servicios:
        exists = execute_query("SELECT id FROM servicios WHERE nombre = %s", (nombre,))
        if not exists:
            logger.info(f"Inserting Servicio: {nombre}")
            execute_update(
                "INSERT INTO servicios (nombre, precio_base, precio_variable, duracion_min) VALUES (%s, %s, %s, %s)",
                (nombre, precio, variable, duracion)
            )
        else:
            logger.info(f"Servicio already exists: {nombre}")

    # 3. Reglas de Bloqueo
    # "No Peluquería in Santa Isabel on Sundays"
    # First get IDs
    res_sede = execute_query("SELECT id FROM sedes WHERE nombre = 'Santa Isabel'")
    if res_sede:
        sede_id = res_sede[0]['id']
        
        # Rule: Peluquería (matches 'Peluquería%') blocked on Sunday (0)
        # Check if rule exists
        exists_rule = execute_query(
            "SELECT id FROM reglas_bloqueo WHERE sede_id = %s AND servicio_name_pattern = 'Peluquería%' AND dia_semana = 0",
            (sede_id,)
        )
        if not exists_rule:
             logger.info("Inserting Rule: No Peluquería in Santa Isabel on Sundays")
             execute_update(
                 "INSERT INTO reglas_bloqueo (sede_id, servicio_name_pattern, dia_semana, razon) VALUES (%s, %s, %s, %s)",
                 (sede_id, 'Peluquería%', 0, 'No hay estilistas los domingos')
             )
    
    logger.info("Seeding complete.")

if __name__ == "__main__":
    seed_data()
