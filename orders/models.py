from decimal import Decimal

from pydantic import BaseModel, Field


class Order(BaseModel):
    order_id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    email: str
    total: Decimal = Field(gt=0, decimal_places=2)
    card: str = "tok_visa"
