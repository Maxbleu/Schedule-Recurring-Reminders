# Schedule Recurring Reminders API

API para crear y gestionar recordatorios programados con soporte para fechas específicas y recurrencia.

## Características

- ✅ Autenticación JWT (heredada de f1-cron-events)
- ✅ CRUD completo de recordatorios
- ✅ Soporte para fechas específicas
- ✅ Recurrencia: diaria, semanal, mensual, yearly, custom, o cron expression
- ✅ **Expresiones Cron** (6 campos: segundo, minuto, hora, día, mes, día de semana)
- ✅ Programación automática via APScheduler
- ✅ Callback URL para notificaciones
- ✅ Logs de ejecución

## Instalación

```bash
# Crear entorno virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# o
.\venv\Scripts\activate   # Windows

# Instalar dependencias
pip install -r requirements.txt

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tus valores
```

## Uso

```bash
# Ejecutar el servidor
python app/main.py
```

La API estará disponible en: http://localhost:8000

Documentación interactiva: http://localhost:8000/docs

## Endpoints

### Auth
Todos los endpoints requieren header: `Authorization: Bearer <JWT_TOKEN>`

### Endpoints públicos (sin auth)
- `GET /` - Info del servicio
- `GET /health` - Health check

### Endpoints protegidos
- `POST /reminders` - Crear recordatorio
- `GET /reminders` - Listar recordatorios (con paginación)
- `GET /reminders/{id}` - Obtener recordatorio específico
- `PUT /reminders/{id}` - Actualizar recordatorio
- `DELETE /reminders/{id}` - Eliminar recordatorio
- `POST /reminders/{id}/trigger` - Disparo manual
- `GET /reminders/{id}/logs` - Logs de un recordatorio
- `GET /logs` - Todos los logs

## Modelos

### Reminder Types
- `specific_date`: Para una fecha específica
- `recurring`: Para recurrencia

### Recurrence Types
- `daily`: Todos los días a una hora
- `weekly`: Días específicos de la semana
- `monthly`: Día específico del mes
- `yearly`: Una vez al año
- `custom`: Intervalo personalizado (minutes, hours, days, weeks)
- `cron`: **Expresión Cron** (6 campos personalizados)

## Expresiones Cron

Formato de 6 campos: `[Second] [Minute] [Hour] [Day of Month] [Month] [Day of Week]`

### Ejemplos

```bash
# Cada 2 horas (14:00, 16:00, 18:00, 20:00) solo el día 25 de cada mes
0 0 14-20/2 25 * *

# Cada lunes y miércoles a las 9:30 AM
0 30 9 * * 1,3

# Cada 15 minutos
0 */15 * * * *

# Todos los días a las 8:00 AM
0 0 8 * * *

# Cada 5 minutos entre las 9:00 AM y 5:00 PM
0 */5 9-17 * * *
```

### Formatos populares

| Expresión | Descripción |
|-----------|-------------|
| `0 0 * * *` | Diario a medianoche |
| `0 */2 * * *` | Cada 2 horas |
| `0 30 9 * * 1-5` | Lunes a viernes a las 9:30 AM |
| `0 0 14 25 * *` | Día 25 a las 2:00 PM |
| `0 */15 * * * *` | Cada 15 minutos |

## Ejemplo de uso

```bash
# Crear un recordatorio recurrente (cada 2 horas)
curl -X POST http://localhost:8000/reminders \
  -H "Authorization: Bearer your-jwt-token" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Check emails",
    "description": "Review inbox and respond",
    "reminder_type": "recurring",
    "recurrence": {
      "type": "custom",
      "interval_value": 2,
      "interval_unit": "hours"
    },
    "callback_url": "https://your-service.com/webhook/reminder"
  }'

# Crear recordatorio para fecha específica
curl -X POST http://localhost:8000/reminders \
  -H "Authorization: Bearer your-jwt-token" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Meeting",
    "description": "Team standup",
    "reminder_type": "specific_date",
    "scheduled_datetime": "2026-05-30T10:00:00",
    "callback_url": "https://your-service.com/webhook/reminder"
  }'

# Crear recordatorio con expresión cron (cada 2 horas entre 14-20h, solo día 25)
curl -X POST http://localhost:8000/reminders \
  -H "Authorization: Bearer your-jwt-token" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Monthly report",
    "description": "Run on the 25th every 2 hours from 2PM to 8PM",
    "reminder_type": "recurring",
    "recurrence": {
      "type": "cron",
      "cron_expression": "0 0 14-20/2 25 * *"
    },
    "callback_url": "https://your-service.com/webhook/reminder"
  }'

# Cada lunes y miércoles a las 9:30 AM
curl -X POST http://localhost:8000/reminders \
  -H "Authorization: Bearer your-jwt-token" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Team standup",
    "reminder_type": "recurring",
    "recurrence": {
      "type": "cron",
      "cron_expression": "0 30 9 * * 1,3"
    },
    "callback_url": "https://your-service.com/webhook/reminder"
  }'
```

## Configuración

Variables en `.env`:
- `SECRET_KEY`: Clave secreta para JWT
- `ALGORITHM`: Algoritmo JWT (default: HS256)
- `ID_PAYLOAD_JWT`: ID para validar token
- `SUB_PAYLOAD_JWT`: Subject para validar token
- `STORAGE_PATH`: Path al archivo JSON de storage
- `DEBUG`: Modo debug (true/false)

## Docker

```bash
docker build -t schedule-reminders .
docker run -p 8000:8000 schedule-reminders
```