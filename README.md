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

```bash
export PYTHONPATH=.
pytest
```

## AWS Lambda

El handler expuesto es `src.handler.handler` (Mangum sobre la app Flask). Empaqueta el proyecto con dependencias y configura el runtime Python 3.12.
