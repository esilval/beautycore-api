from pydantic import Field

from src.shared.schemas import SchemaModel


class BranchCreate(SchemaModel):
    name: str = Field(min_length=1, max_length=100)
    address: str | None = Field(default=None, max_length=255)
    city: str | None = Field(default=None, max_length=50)


class ServiceCreate(SchemaModel):
    branch_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=100)
    price: int = Field(ge=0)
    duration_minutes: int = Field(ge=1)
    buffer_minutes: int = Field(default=15, ge=0)
