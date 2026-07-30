"""
api/v1/schemas/strategy_template.py

Pydantic v2 schemas for the Template Gallery. Reuses StrategyDefinitionSchema
(api/v1/schemas/strategy_builder.py) directly for `definition` — a
template's definition is exactly the same shape a strategy's
builder_definition is, so no separate schema for it.
"""

from pydantic import BaseModel, Field

from src.api.v1.schemas.strategy_builder import StrategyDefinitionSchema
from src.services.strategy_templates import StrategyTemplate


class StrategyTemplateResponse(BaseModel):
    id: str
    name: str
    description: str
    category: str
    definition: StrategyDefinitionSchema

    @classmethod
    def from_domain(cls, template: StrategyTemplate) -> "StrategyTemplateResponse":
        return cls(id=template.id, name=template.name, description=template.description, category=template.category, definition=template.definition)


class InstantiateTemplateRequest(BaseModel):
    new_name: str = Field(min_length=1, max_length=100)
