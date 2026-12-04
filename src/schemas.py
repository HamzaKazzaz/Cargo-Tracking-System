from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ShipmentHistoryBase(BaseModel):
    status: str
    location: str


class ShipmentHistoryCreate(ShipmentHistoryBase):
    pass


class ShipmentHistoryResponse(ShipmentHistoryBase):
    id: int
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class ShipmentBase(BaseModel):
    sender_name: str = Field(..., min_length=2, max_length=100, examples=["Ahmet Yılmaz"])
    receiver_name: str = Field(..., min_length=2, max_length=100, examples=["Ayşe Demir"])
    receiver_address: str = Field(..., min_length=5, max_length=255, examples=["Kadıköy, İstanbul"])
    weight_kg: float = Field(..., gt=0, examples=[2.5])

    @field_validator("sender_name", "receiver_name", "receiver_address")
    @classmethod
    def values_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


class ShipmentCreate(ShipmentBase):
    pass


class ShipmentStatusUpdate(BaseModel):
    status: str = Field(..., examples=["IN_TRANSIT"])
    location: str = Field(..., examples=["Kadıköy Aktarma Merkezi"])


class ShipmentResponse(ShipmentBase):
    id: int
    tracking_code: str
    status: str
    created_at: datetime
    history: List[ShipmentHistoryResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
