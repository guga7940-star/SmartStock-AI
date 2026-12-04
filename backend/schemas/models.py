from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator

class ProductIn(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    category: str = "General"
    description: str = ""
    purchase_price: float = Field(ge=0)
    sale_price: float = Field(ge=0)
    stock: int = Field(ge=0)
    min_stock: int = Field(ge=0)
    safety_stock: int = Field(ge=0)
    lead_time_days: int = Field(ge=0)
    supplier: str = ""
    perishable: bool = False

class ProductOut(ProductIn):
    model_config = ConfigDict(from_attributes=True)

class ForecastIn(BaseModel):
    product_id: str

class RecommendationIn(BaseModel):
    product_id: str
    forecast_units: float = Field(ge=0)
    coverage_days: int = Field(default=7, ge=1)
    pending_units: int = Field(default=0, ge=0)

class AssistantIn(BaseModel):
    scenario: dict | str

class AskIn(BaseModel):
    question: str = Field(min_length=3)

    @field_validator("question")
    @classmethod
    def question_must_contain_text(cls, value):
        cleaned=value.strip()
        if len(cleaned)<3:
            raise ValueError("La pregunta debe contener al menos tres caracteres no vacíos.")
        return cleaned

class OrderLine(BaseModel):
    product_id: str
    quantity: int = Field(gt=0)

class OrderIn(BaseModel):
    items: list[OrderLine] = Field(min_length=1)
    explanation: str | None = Field(default=None, max_length=4000)
    explanation_provider: Literal["groq","ollama"] | None = None

    @field_validator("explanation")
    @classmethod
    def explanation_must_contain_text(cls, value):
        if value is not None:
            cleaned=value.strip()
            if not cleaned:
                raise ValueError("La explicación no puede estar vacía.")
            return cleaned
        return value

    @model_validator(mode="after")
    def explanation_requires_provider(self):
        if (self.explanation is None) != (self.explanation_provider is None):
            raise ValueError("La explicación y su proveedor deben enviarse juntos.")
        return self
