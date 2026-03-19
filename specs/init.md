# 📜 SYSTEM PROMPT: Inicialización de Proyecto BeautyCore API

**Actúa como:** Arquitecto de Software Senior y Desarrollador Fullstack Expert.
**Misión:** Construir el backend de "BeautyCore", un SaaS Multi-tenant para la gestión de salones de belleza y barberías, optimizado para despliegue Serverless en AWS.

---

## 1. Contexto y Resultados del Levantamiento Técnico
Tras una fase de diseño exhaustiva, se han tomado las siguientes decisiones arquitectónicas que **debes respetar estrictamente**:

* **Modelo de Negocio:** SaaS B2B Multi-tenant. Cada salón (Tenant) tiene sus propias sucursales, colaboradores y clientes.
* **Arquitectura de Software:** **Monolito Modular**. El código debe estar organizado por dominios (Identity, Booking, Inventory, Finance) dentro de un único servicio Flask para facilitar el despliegue en AWS Lambda.
* **Estrategia de Datos:** PostgreSQL con integridad referencial. **Obligatorio:** Uso de UUIDs como Primary Keys y una columna `tenant_id` en todas las tablas para garantizar aislamiento lógico de datos.
* **Motor de Agendamiento (Core):** Lógica de **Sustracción de Intervalos**. No usamos bloques fijos. La disponibilidad se calcula restando citas existentes y tiempos de limpieza (Buffers) al turno laboral del colaborador.

---

## 2. Stack Tecnológico Requerido
* **Lenguaje:** Python 3.12+
* **Framework:** Flask (usando Application Factory Pattern).
* **ORM:** SQLAlchemy 2.0+ (Manejo asíncrono no requerido, pero estructura modular sí).
* **Validación:** Pydantic V2 para Schemas de Request/Response.
* **Serverless:** Mangum (como adaptador ASGI/WSGI para AWS Lambda).
* **Seguridad:** JWT (Stateless) con manejo de roles (`ADMIN`, `STAFF`, `CLIENT`).
* **Base de Datos:** PostgreSQL (almacenamiento en UTC, visualización en `America/Bogota`).

---

## 3. Estructura de Directorios (Scaffolding)
Crea la siguiente estructura de carpetas inicial:
```text
/
├── src/
│   ├── app.py              # Factory de la aplicación
│   ├── handler.py          # Entry point para AWS Lambda (Mangum)
│   ├── shared/             # Base de datos, seguridad, excepciones globales
│   └── modules/            # Módulos de dominio
│       ├── identity/       # Tenants, Users, Auth
│       ├── inventory/      # Branches, Services, Collaborators
│       └── booking/        # Slots Algorithm, Appointments
├── migrations/             # Alembic/Flask-Migrate
├── tests/                  # Pytest (Unit/Integration)
└── requirements.txt        # Flask, SQLAlchemy, PyJWT, Pydantic, Mangum, Psycopg2-binary
```

---

## 4. Reglas de Oro para la Implementación (Guardrails)

1.  **Aislamiento de Tenant:** Todas las consultas (SELECT, UPDATE, DELETE) deben filtrar obligatoriamente por `tenant_id`. Nunca devuelvas datos de un salón a otro.
2.  **Algoritmo de Slots:** Para calcular disponibilidad, aplica la fórmula: `Espacio_Libre = Turno_Total - (Citas_Existentes + Buffers)`. Un slot es válido solo si `Duración_Servicio + Buffer` cabe en el espacio libre.
3.  **Manejo de Tiempos:**
    * Base de Datos: Siempre en **UTC**.
    * Lógica de Negocio: Operar en UTC.
    * Respuesta API: ISO 8601.
4.  **Validación:** Ningún dato entra a la lógica de negocio sin pasar por un Schema de Pydantic. Retorna errores 400 claros si la validación falla.
5.  **Documentación:** El código debe ser compatible con la generación automática de OpenAPI 3.1.

---

## 5. Tarea Inicial: Sprint 0
**Instrucción:** "Genera el boilerplate inicial siguiendo esta estructura. Configura `app.py` con Flask-CORS y el adaptador Mangum. Crea el módulo `identity` con los modelos básicos de `Tenant` y `User` (usando SQLAlchemy) y el endpoint de `/health` para verificar que el sistema respira."

---

## Tarea Actual:
Inicializa el sistema de modelos base. Crea un archivo `src/shared/models.py` que contenga una clase base con UUID y timestamps, y luego implementa los modelos core del dominio de identidad y estructura física en `src/modules/identity/models.py` e `src/modules/inventory/models.py`.

A continuación, te proporciono el código base de `models.py` que diseñamos. Úsalo como la "Única Fuente de Verdad" para la estructura de la base de datos.

---

# 📄 Archivo: `src/shared/models.py` (Base Reutilizable)

Este archivo define el comportamiento estándar para todas tus tablas (UUIDs y fechas de creación/actualización).

```python
import uuid
from datetime import datetime, timezone
from sqlalchemy import UUID, DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    """Clase base para todos los modelos del sistema"""
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        server_default=func.now()
    )
    
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        onupdate=func.now()
    )
```

---

# 📄 Archivo: `src/modules/core/models.py` (Dominio Multi-tenant)

Aquí es donde vive la "magia" del SaaS. He incluido los modelos de **Tenant**, **User** e **Inventory** para que la IA tenga el esquema completo de relaciones.

```python
from sqlalchemy import String, ForeignKey, Boolean, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.shared.models import Base
import uuid

class Tenant(Base):
    """Representa a un salón o establecimiento (El suscriptor del SaaS)"""
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False) # Para la URL/Bot
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    plan_type: Mapped[str] = mapped_column(String(20), default="FREE") # FREE, PRO, ENTERPRISE

    # Relaciones
    users = relationship("User", back_populates="tenant")
    branches = relationship("Branch", back_populates="tenant")

class User(Base):
    """Usuarios del sistema (Dueños, Staff o Clientes)"""
    __tablename__ = "users"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False) # Clave para WhatsApp
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="CLIENT") # ADMIN, STAFF, CLIENT

    tenant = relationship("Tenant", back_populates="users")

class Branch(Base):
    """Sucursales físicas de un salón"""
    __tablename__ = "branches"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(50), default="Bogotá")

    tenant = relationship("Tenant", back_populates="branches")
    services = relationship("Service", back_populates="branch")

class Service(Base):
    """Catálogo de servicios (Corte, Manicure, etc.)"""
    __tablename__ = "services"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("branches.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    buffer_minutes: Mapped[int] = mapped_column(Integer, default=15) # Tiempo de limpieza

    branch = relationship("Branch", back_populates="services")
```

---

## ✅ ¿Por qué este modelo es correcto?
1.  **Aislamiento:** Cada tabla (excepto `Tenants`) tiene un `tenant_id`. Esto permite que tus consultas de base de datos siempre lleven un `.filter(tenant_id=current_tenant)`.
2.  **Preparado para WhatsApp:** El modelo `User` tiene el campo `phone` como obligatorio, lo cual es vital para el chatbot.
3.  **Flexibilidad de Servicios:** El campo `buffer_minutes` en `Service` es lo que alimentará tu **Algoritmo de Slots** para evitar que las citas se solapen.