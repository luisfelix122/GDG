# GoogleSpaAgent - Sistema Multi-Agente para Gestión de Citas

GoogleSpaAgent es una Prueba de Concepto (POC) de un sistema de agentes inteligentes basado en el **Google Agent Development Kit (ADK)** diseñado para automatizar la gestión de citas y consultas en un salón de belleza vía WhatsApp (simulado vía API).

## 🚀 Arquitectura Técnica

El sistema utiliza una arquitectura jerárquica de agentes para manejar diferentes intenciones del usuario:

*   **Framework de Agentes**: Google ADK (Python implementation)
*   **Backend API**: FastAPI (Wrapper para exponer los agentes)
*   **Base de Datos**: PostgreSQL
*   **Lenguaje**: Python 3.10+

### Estructura de Agentes
1.  **Root Agent (Recepción)**: Analiza la intención inicial y enruta la conversación.
2.  **Hair Agent (Peluquería)**: Especialista en cortes, tintes y laceados. Maneja reglas de negocio complejas como restricciones de días y precios variables.
3.  **Aesthetic Agent (Estética)**: Especialista en maquillaje y uñas.
4.  **Promo Agent (Promociones)**: Especialista en ofertas.

## 📋 Requisitos Previos

*   Python 3.10 o superior.
*   PostgreSQL instalado y corriendo.
*   Variable de entorno `DATABASE_URL` configurada o acceso a un servidor local.
*   Cuenta de Meta Developers (para la integración con WhatsApp Cloud API).

## 🛠️ Instalación y Configuración

1.  **Clonar el repositorio y entrar al directorio:**
    ```bash
    cd GoogleSpaAgent
    ```

2.  **Crear y activar un entorno virtual (Recomendado):**
    ```bash
    python -m venv venv
    # En Windows:
    venv\Scripts\activate
    # En Mac/Linux:
    source venv/bin/activate
    ```

3.  **Instalar dependencias:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configurar la Base de Datos:**
    *   Asegúrate de tener una base de datos creada (ej. `googlespaagent`).
    *   Ejecuta el script de esquema para crear las tablas:
        ```bash
        psql -d googlespaagent -f database/schema.sql
        ```
    *   **Ingestión de Datos**: Ejecuta el script de población de datos reales:
        ```bash
        # Opción 1: Python
        python database/seed_real_data.py
        # Opción 2: SQL Directo
        psql -d googlespaagent -f database/seed_data.sql
        ```

5.  **Variables de Entorno:**
    Crea un archivo `.env` en la raíz con las siguientes claves:
    ```env
    # General
    GOOGLE_API_KEY=tu_api_key_aqui
    DATABASE_URL=postgresql://usuario:password@localhost:5432/googlespaagent
    
    # WhatsApp Integration
    WEBHOOK_VERIFY_TOKEN=tu_token_de_verificacion_secreto
    WHATSAPP_API_TOKEN=tu_token_de_acceso_permanente
    PHONE_NUMBER_ID=id_del_numero_de_whatsapp
    ```

## ▶️ Ejecución

Para iniciar el servidor de desarrollo:

```bash
uvicorn app:app --reload
```

La API estará disponible en `http://localhost:8000`.

## 📱 Integración con WhatsApp

GoogleSpaAgent expone endpoints específicos para conectarse con la API de WhatsApp Business Cloud.

### 1. Verificación del Webhook
Meta realiza una petición `GET` para validar el endpoint.
*   **Endpoint**: `GET /webhook`
*   **Parámetros**: `hub.mode`, `hub.verify_token`, `hub.challenge`.
*   **Configuración**: En el Dashboard de Meta, configura la "Callback URL" apuntando a `https://tu-dominio.com/webhook` y asegúrate de que el "Verify Token" coincida con tu `WEBHOOK_VERIFY_TOKEN`.

### 2. Recepción de Mensajes
Meta envía los mensajes entrantes vía `POST`.
*   **Endpoint**: `POST /webhook`
*   **Funcionalidad**: Recibe el payload JSON de WhatsApp, extrae el mensaje del usuario y su número de teléfono, lo procesa a través de los agentes y envía la respuesta de vuelta al usuario en WhatsApp.

### Uso Directo de la API (Simulación / Debug)

**Endpoint:** `POST /chat`

```json
{
  "user_message": "Hola, quisiera agendar un corte en Santa Isabel",
  "session_id": "user_123"
}
```

## 📂 Estructura del Proyecto

*   `agents/`: Definición de los agentes (Root, Hair, etc.) y sus prompts.
*   `services/`: Lógica de negocio core (e.g., `BookingValidator` para reglas de negocio complejas).
*   `tools/`: Herramientas funcionales (conexión a BD, validación de calendario).
*   `database/`: Scripts SQL de esquema y datos (`seed_data.sql`).
*   `tests/`: Scripts de verificación para integraciones y reglas.
*   `app.py`: Punto de entrada de la aplicación FastAPI y orquestación de webhooks.