# BeautyCore API

Backend SaaS multi-tenant para salones de belleza y barberías (monolito modular Flask, despliegue serverless en AWS).

## Requisitos

- Python 3.12+
- PostgreSQL en producción (SQLite por defecto solo para desarrollo local)

## Configuración local

```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Desde la raíz del repositorio, usa `PYTHONPATH=.` para importar el paquete `src`:

```bash
export PYTHONPATH=.
export FLASK_APP=src.app:create_app
flask run
# Health: http://127.0.0.1:5000/health
```

## API (Sprint 1–2)

| Método | Ruta | Auth |
|--------|------|------|
| POST | `/api/v1/auth/register` | No |
| POST | `/api/v1/auth/login` | No |
| POST/GET | `/api/v1/inventory/branches` (+ `GET /.../<id>`) | Bearer JWT |
| POST/GET | `/api/v1/inventory/services` (+ `GET /.../<id>`, `?branch_id=`) | Bearer JWT |
| GET | `/api/v1/booking/status` | No (boilerplate) |

Variables: `JWT_SECRET_KEY` (opcional; por defecto `SECRET_KEY`), `JWT_EXPIRATION_SECONDS`.

## Base de datos (Alembic / Flask-Migrate)

```bash
export PYTHONPATH=.
export FLASK_APP=src.app:create_app
flask db upgrade
```

Para generar nuevas revisiones tras cambiar modelos:

```bash
flask db migrate -m "descripción"
flask db upgrade
```

## Pruebas

Estructura alineada a **hexagonal / por módulo**:

- `tests/shared/` — smoke (`/health`).
- `tests/identity/` — API auth + inventario (adaptador HTTP).
- `tests/booking/` — dominio de disponibilidad (`test_booking_logic.py`, `test_interval_overlap.py`), persistencia (`test_availability_persistence.py`), superficie HTTP (`test_api_surface.py`).
- `tests/conftest.py` — fixtures de app/BD; `tests/support/` — builders (tiempo) sin acoplar al dominio.

```bash
export PYTHONPATH=.
pytest
```

## AWS Lambda

El handler expuesto es `src.handler.handler` (Mangum sobre la app Flask). Empaqueta el proyecto con dependencias y configura el runtime Python 3.12.
