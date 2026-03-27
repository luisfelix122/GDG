import os
import psycopg2
import logging
from psycopg2.extras import RealDictCursor
from typing import List, Dict, Any, Optional
import json
from functools import lru_cache

logger = logging.getLogger("GoogleSpaAgent.db")

# Database connection string from environment variables
DB_DSN = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/googlespaagent")

def get_db_connection():
    """Establishes a connection to the PostgreSQL database."""
    try:
        conn = psycopg2.connect(DB_DSN)
        return conn
    except Exception as e:
        logger.error(f"Error connecting to database: {e}")
        return None

def execute_query(query: str, params: tuple = None) -> List[Dict[str, Any]]:
    """Executes a SELECT query and returns results as a list of dicts."""
    conn = get_db_connection()
    if not conn:
        return []
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            logger.info(f"Executing Query: {query} | Params: {params}")
            cur.execute(query, params)
            results = cur.fetchall()
            return [dict(row) for row in results]
    except Exception as e:
        logger.error(f"Query execution error: {e}")
        return []
    finally:
        if conn:
            conn.close()

def execute_update(query: str, params: tuple = None) -> Any:
    """
    Executes an INSERT/UPDATE/DELETE query and commits the transaction.
    Returns the ID of the inserted row if available (RETURNING id), else None.
    """
    conn = get_db_connection()
    if not conn:
        raise Exception("Database connection failed")
    
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            ret = None
            if cur.description:
                ret = cur.fetchone()[0]
            conn.commit()
            return ret
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

def check_blocking_rules(sede_id: int, service_name: str, date_obj) -> bool:
    """
    Checks if a service is blocked for a specific sede and date (day of week).
    Returns True if BLOCKED, False if ALLOWED.
    """
    day_of_week = date_obj.weekday() # 0 = Monday, 6 = Sunday. 
    # Adjust to our DB schema where hypothetically 0=Sunday (if using different standard)
    # Let's assume Python weekday 6 (Sunday) maps to DB 0 for consistency with requirements "Dom=0" often used.
    # User requirement: "Peluquería" en "Santa Isabel" blocked on Sundays.
    
    # We'll stick to Python's weekday(): Mon=0 ... Sun=6
    
    conn = get_db_connection()
    if not conn:
        return False # Fail open or closed? Let's fail open but log.

    try:
        with conn.cursor() as cur:
            # Simple pattern match query
            query = """
                SELECT COUNT(*) FROM reglas_bloqueo 
                WHERE sede_id = %s 
                AND %s LIKE servicio_name_pattern
                AND dia_semana = %s
            """
            cur.execute(query, (sede_id, service_name, day_of_week))
            count = cur.fetchone()[0]
            return count > 0
    finally:
        if conn:
            conn.close()

def get_sedes_with_services() -> str:
    """
    Retrieves all sedes and their available services.
    Returns:
        JSON string with list of sedes, each containing a list of service names.
    """
    conn = get_db_connection()
    if not conn:
        return '{"status": "error", "message": "Database connection failed."}'
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Get all sedes
            cur.execute("SELECT id, nombre, direccion FROM sedes")
            sedes = cur.fetchall()
            
            result = []
            for sede in sedes:
                sede_id = sede['id']
                # Get services for this sede
                query = """
                    SELECT s.nombre 
                    FROM servicios s
                    JOIN sede_servicios ss ON s.id = ss.servicio_id
                    WHERE ss.sede_id = %s AND ss.activo = TRUE
                """
                cur.execute(query, (sede_id,))
                services = [row['nombre'] for row in cur.fetchall()]
                
                result.append({
                    "id": sede_id,
                    "nombre": sede['nombre'],
                    "direccion": sede['direccion'],
                    "servicios": services
                })
            
            return json.dumps({"status": "success", "sedes": result}, indent=2)
    except Exception as e:
        logger.error(f"Error fetching sedes with services: {e}")
        return f'{{"status": "error", "message": "Failed to fetch data: {str(e)}"}}'
    finally:
        if conn:
            conn.close()

@lru_cache(maxsize=128)
def get_sede_service_config(sede_id: int, servicio_id: int, dia_semana_db: int) -> Optional[Dict[str, Any]]:
    """
    Fetches consolidated configuration for a Sede, Service, and Day to avoid N+1 queries.
    Results are cached to minimize DB roundtrips for static business rules.
    """
    query = """
        SELECT 
            s.id AS sede_id, s.nombre AS sede_nombre, s.admite_reservas,
            sv.id AS servicio_id, sv.nombre AS servicio_nombre, sv.categoria,
            ss.id AS ss_id, ss.permite_reserva, ss.capacidad_simultanea, ss.activo AS ss_activo,
            h.id AS h_id, h.apertura, h.cierre, h.es_laborable,
            rb.mensaje_error AS regla_bloqueo_msg
        FROM sedes s
        LEFT JOIN servicios sv ON sv.id = %s
        LEFT JOIN sede_servicios ss ON ss.sede_id = s.id AND ss.servicio_id = sv.id
        LEFT JOIN horarios_sede h ON h.sede_id = s.id AND h.dia_semana = %s
        LEFT JOIN reglas_bloqueo rb ON rb.sede_id = s.id AND rb.dia_semana = %s AND rb.categoria_bloqueada = sv.categoria
        WHERE s.id = %s
    """
    results = execute_query(query, (servicio_id, dia_semana_db, dia_semana_db, sede_id))
    return results[0] if results else None

