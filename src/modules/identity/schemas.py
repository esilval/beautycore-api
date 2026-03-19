from pydantic import EmailStr, Field

from src.shared.schemas import SchemaModel


class UserRegister(SchemaModel):
    tenant_name: str = Field(min_length=1, max_length=100)
    tenant_slug: str | None = Field(default=None, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: str = Field(min_length=5, max_length=20)
    full_name: str = Field(min_length=1, max_length=100)


class UserLogin(SchemaModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
