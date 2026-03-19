from __future__ import annotations

import uuid

from flask import g, jsonify, request
from sqlalchemy import select

from src.modules.inventory import inventory_bp
from src.modules.inventory.models import Branch, Service
from src.modules.inventory.schemas import BranchCreate, ServiceCreate
from src.shared.database import db
from src.shared.exceptions import ApiError
from src.shared.security import require_auth


def _branch_for_tenant(branch_id: uuid.UUID) -> Branch:
    row = db.session.scalar(
        select(Branch).where(
            Branch.id == branch_id,
            Branch.tenant_id == g.tenant_id,
        )
    )
    if row is None:
        raise ApiError("Sucursal no encontrada", status_code=404)
    return row


@inventory_bp.post("/branches")
@require_auth
def create_branch():
    body = BranchCreate.model_validate_json(request.get_data() or b"{}")
    branch = Branch(
        tenant_id=g.tenant_id,
        name=body.name.strip(),
        address=body.address.strip() if body.address else None,
        city=(body.city.strip() if body.city else None) or "Bogotá",
    )
    db.session.add(branch)
    db.session.commit()
    return jsonify(_branch_to_dict(branch)), 201


@inventory_bp.get("/branches")
@require_auth
def list_branches():
    rows = db.session.scalars(
        select(Branch)
        .where(Branch.tenant_id == g.tenant_id)
        .order_by(Branch.name)
    ).all()
    return jsonify([_branch_to_dict(b) for b in rows])


@inventory_bp.get("/branches/<uuid:branch_id>")
@require_auth
def get_branch(branch_id: uuid.UUID):
    branch = _branch_for_tenant(branch_id)
    return jsonify(_branch_to_dict(branch))


@inventory_bp.post("/services")
@require_auth
def create_service():
    body = ServiceCreate.model_validate_json(request.get_data() or b"{}")
    try:
        bid = uuid.UUID(body.branch_id)
    except ValueError as e:
        raise ApiError("branch_id inválido", status_code=400) from e
    _branch_for_tenant(bid)

    svc = Service(
        tenant_id=g.tenant_id,
        branch_id=bid,
        name=body.name.strip(),
        price=body.price,
        duration_minutes=body.duration_minutes,
        buffer_minutes=body.buffer_minutes,
    )
    db.session.add(svc)
    db.session.commit()
    return jsonify(_service_to_dict(svc)), 201


@inventory_bp.get("/services")
@require_auth
def list_services():
    q = select(Service).where(Service.tenant_id == g.tenant_id)
    branch_raw = request.args.get("branch_id")
    if branch_raw:
        try:
            bid = uuid.UUID(branch_raw)
        except ValueError as e:
            raise ApiError("branch_id inválido", status_code=400) from e
        _branch_for_tenant(bid)
        q = q.where(Service.branch_id == bid)
    rows = db.session.scalars(q.order_by(Service.name)).all()
    return jsonify([_service_to_dict(s) for s in rows])


@inventory_bp.get("/services/<uuid:service_id>")
@require_auth
def get_service(service_id: uuid.UUID):
    svc = db.session.scalar(
        select(Service).where(
            Service.id == service_id,
            Service.tenant_id == g.tenant_id,
        )
    )
    if svc is None:
        raise ApiError("Servicio no encontrado", status_code=404)
    return jsonify(_service_to_dict(svc))


def _branch_to_dict(b: Branch) -> dict:
    return {
        "id": str(b.id),
        "tenant_id": str(b.tenant_id),
        "name": b.name,
        "address": b.address,
        "city": b.city,
        "created_at": b.created_at.isoformat() if b.created_at else None,
        "updated_at": b.updated_at.isoformat() if b.updated_at else None,
    }


def _service_to_dict(s: Service) -> dict:
    return {
        "id": str(s.id),
        "tenant_id": str(s.tenant_id),
        "branch_id": str(s.branch_id),
        "name": s.name,
        "price": s.price,
        "duration_minutes": s.duration_minutes,
        "buffer_minutes": s.buffer_minutes,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
    }
