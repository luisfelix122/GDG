from datetime import date, time, datetime
from typing import Dict, Any
import logging
from tools.db_tools import execute_query, get_sede_service_config

logger = logging.getLogger("GoogleSpaAgent.Validator")

class BookingValidator:
    @staticmethod
    def validate_slot(sede_id: int, servicio_id: int, date_obj: date, time_obj: time) -> Dict[str, Any]:
        """
        Validates if a slot is available based on business rules.
        Returns: {"valid": bool, "message": str}
        """
        logger.info(f"Validating slot: Sede {sede_id}, Service {servicio_id}, {date_obj} {time_obj}")

        # 0. Advance Booking Rule (1 Day Notice)
        # "Todas las citas deben realizarse con un día de anticipación."
        today = datetime.now().date()
        if date_obj <= today:
            return {"valid": False, "message": "Todas las citas deben realizarse con un día de anticipación."}

        # 1. Fetch Consolidated Configuration (Cached)
        dia_semana_db = (date_obj.weekday() + 1) % 7
        config = get_sede_service_config(sede_id, servicio_id, dia_semana_db)

        if not config:
            return {"valid": False, "message": "Sede no encontrada."}
            
        if not config['servicio_nombre']:
            return {"valid": False, "message": "Servicio no encontrado."}
            
        if not config['admite_reservas']:
            return {"valid": False, "message": f"Lo siento, en la sede {config['sede_nombre']} la atención es solo por orden de llegada."}

        # 2. Sede-Servicio Link Check
        if config['ss_id'] is None:
            return {"valid": False, "message": "Este servicio no se ofrece en esta sede."}
            
        if not config['permite_reserva']:
            return {"valid": False, "message": f"En esta sede, el servicio {config['servicio_nombre']} es por orden de llegada."}
            
        capacidad = config['capacidad_simultanea']

        # 3. Operating Hours Check
        if config['h_id'] is None:
            return {"valid": False, "message": "La sede no atiende este día."}
            
        apertura = config['apertura']
        cierre = config['cierre']
        
        if time_obj < apertura or time_obj >= cierre:
             return {"valid": False, "message": f"Nuestro horario de atención es de {apertura} a {cierre}."}

        # 4. Category Blocking Rules
        if config['regla_bloqueo_msg']:
             return {"valid": False, "message": config['regla_bloqueo_msg']}
             
        # Support dynamic check variables
        service = {'categoria': config['categoria'], 'nombre': config['servicio_nombre']}

        # 5. Concurrency Check (Max Capacity)
        count_query = """
            SELECT COUNT(*) as count 
            FROM citas 
            WHERE sede_id = %s AND servicio_id = %s AND fecha = %s AND hora = %s AND estado != 'CANCELLED'
        """
        count_res = execute_query(count_query, (sede_id, servicio_id, date_obj, time_obj))
        current_count = count_res[0]['count']
        
        if current_count >= capacidad:
             return {"valid": False, "message": "No hay disponibilidad para este servicio a esta hora (Cupo lleno)."}

        # 6. Cross-Category Conflict (Makeup vs Nails)
        # "Uñas Acrílicas" is the specific one usually, but let's check Category 'UÑAS' vs 'MAQUILLAJE' logic generally if requested,
        # OR specific Conflict map like existing code.
        # User Rquest: "If category is 'MAQUILLAJE', check if there are ANY appointments ... with service category 'UÑAS'".
        
        conflict_target = None
        if service['categoria'] == 'MAQUILLAJE':
            conflict_target = 'UÑAS'
        elif service['categoria'] == 'UÑAS':
            conflict_target = 'MAQUILLAJE'
            
        if conflict_target:
            conflict_query = """
                SELECT COUNT(*) as count
                FROM citas c
                JOIN servicios s ON c.servicio_id = s.id
                WHERE c.sede_id = %s AND c.fecha = %s AND c.hora = %s 
                AND c.estado != 'CANCELLED'
                AND s.categoria = %s
            """
            # Note: Checking for *ANY* Uñas? Or just 'Uñas Acrílicas'? 
            # Request says: "check if there are ANY appointments ... with service category 'UÑAS' (specifically 'Uñas Acrílicas' logic)". 
            # I will check purely by Category to be safe/broad as per "Rule B".
            
            conf_res = execute_query(conflict_query, (sede_id, date_obj, time_obj, conflict_target))
            if conf_res and conf_res[0]['count'] > 0:
                 return {"valid": False, "message": f"No podemos agendar {service['categoria']} y {conflict_target} a la misma hora por disponibilidad de espacio."}

        return {"valid": True, "message": "Slot Valid"}

    @staticmethod
    def validate_day(sede_id: int, servicio_id: int, date_obj: date) -> Dict[str, Any]:
        """
        Validates if a service can be performed at a sede on a given day (regardless of time).
        Checks generic availability (open days) and blocking rules.
        Returns: {"valid": bool, "message": str}
        """
        # 0. Advance Booking Rule
        today = datetime.now().date()
        if date_obj <= today:
            return {"valid": False, "message": "Todas las citas deben realizarse con un día de anticipación."}

        # 1. Fetch Consolidated Configuration (Cached)
        dia_semana_db = (date_obj.weekday() + 1) % 7
        config = get_sede_service_config(sede_id, servicio_id, dia_semana_db)

        if not config:
            return {"valid": False, "message": "Sede no encontrada."}
            
        if not config['servicio_nombre']:
            return {"valid": False, "message": "Servicio no encontrado."}
            
        if not config['admite_reservas']:
             return {"valid": False, "message": f"Lo siento, en la sede {config['sede_nombre']} la atención es solo por orden de llegada."}

        # 3. Check Sede-Servicio Link
        if config['ss_id'] is None:
            return {"valid": False, "message": "Este servicio no se ofrece en esta sede."}
        
        if not config['ss_activo']:
             return {"valid": False, "message": "Este servicio está temporalmente inactivo en esta sede."}
             
        if not config['permite_reserva']:
             return {"valid": False, "message": f"En esta sede, el servicio {config['servicio_nombre']} es por orden de llegada."}

        # 4. Check Operating Days (Generic)
        if config['h_id'] is None:
            return {"valid": False, "message": "La sede no atiende este día."}

        # 5. Category Blocking Rules
        if config['regla_bloqueo_msg']:
             return {"valid": False, "message": config['regla_bloqueo_msg']}

        return {"valid": True, "message": "Day Valid"}

    @staticmethod
    def validate_policy(sede_id: int, servicio_id: int) -> Dict[str, Any]:
        """
        Validates if a service allows reservations at a specific Sede.
        Returns: {"valid": bool, "message": str, "policy": "reservation" | "arrival"}
        """
        # Fetch config (using dummy day=0 to get sede/service config since we skip time checks)
        config = get_sede_service_config(sede_id, servicio_id, 0)

        if not config:
            return {"valid": False, "message": "Sede no encontrada.", "policy": "unknown"}
            
        if not config['servicio_nombre']:
            return {"valid": False, "message": "Servicio no encontrado.", "policy": "unknown"}
            
        if not config['admite_reservas']:
            return {
                "valid": False, 
                "message": f"En la sede {config['sede_nombre']}, la atención es por orden de llegada para TODOS los servicios.",
                "policy": "arrival"
            }

        if config['ss_id'] is None:
            return {"valid": False, "message": "Este servicio no se ofrece en esta sede.", "policy": "unknown"}
            
        if not config['ss_activo']:
             return {"valid": False, "message": "Este servicio está temporalmente inactivo.", "policy": "unavailable"}

        if not config['permite_reserva']:
             return {
                 "valid": False, 
                 "message": f"En la sede {config['sede_nombre']}, el servicio de {config['servicio_nombre']} es por orden de llegada.",
                 "policy": "arrival"
             }

        return {"valid": True, "message": "Reservations allowed.", "policy": "reservation"}
