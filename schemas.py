from pydantic import BaseModel, Field
from typing import Literal


class UserCreate(BaseModel):
    full_name: str = Field(min_length=2)
    email: str
    password: str = Field(min_length=8)


class UserLogin(BaseModel):
    email: str
    password: str


class SpecialtyCreate(BaseModel):
    name: str


class DoctorCreate(BaseModel):
    user_id: int
    specialty_id: int
    room_number: str
    is_active: bool = True


class QueueCreate(BaseModel):
    doctor_id: int


class QueueStatusUpdate(BaseModel):
    status: Literal[
        "waiting",
        "called",
        "in_progress",
        "completed",
        "cancelled"
    ]