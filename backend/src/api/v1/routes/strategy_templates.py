"""
api/v1/routes/strategy_templates.py

Template Gallery endpoints — list/get the static template catalog
(services/strategy_templates.py) and instantiate one into a real,
DRAFT, builder-authored strategy. `instantiate` is a thin wrapper over
the existing StrategyRegistryService.create_strategy() (same "seed a new
draft from an existing definition" shape create_strategy()/clone()
already have in api/v1/routes/strategy_builder.py) — no new persistence
concept, no new service method needed on the registry.
"""

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from src.api.dependencies.auth import CurrentUserDep
from src.api.dependencies.database import AuditServiceDep
from src.api.dependencies.strategy import StrategyRegistryServiceDep
from src.api.v1.schemas.strategy import StrategyResponse
from src.api.v1.schemas.strategy_template import InstantiateTemplateRequest, StrategyTemplateResponse
from src.services.strategy_registry_service import StrategyBuilderError
from src.services.strategy_templates import get_template, get_templates

router = APIRouter(prefix="/strategy-templates", tags=["Strategy Templates"])


def _template_not_found(template_id: str) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": f"Template '{template_id}' not found"})


@router.get("", response_model=list[StrategyTemplateResponse], summary="List the static strategy template catalog")
async def list_templates() -> list[StrategyTemplateResponse]:
    return [StrategyTemplateResponse.from_domain(t) for t in get_templates()]


@router.get("/{template_id}", response_model=StrategyTemplateResponse, summary="Get one template")
async def get_template_by_id(template_id: str) -> StrategyTemplateResponse | JSONResponse:
    template = get_template(template_id)
    if template is None:
        return _template_not_found(template_id)
    return StrategyTemplateResponse.from_domain(template)


@router.post(
    "/{template_id}/instantiate",
    response_model=StrategyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new DRAFT strategy seeded from a template's definition",
)
async def instantiate_template(
    template_id: str,
    request: InstantiateTemplateRequest,
    registry: StrategyRegistryServiceDep,
    audit: AuditServiceDep,
    current_user: CurrentUserDep,
) -> StrategyResponse | JSONResponse:
    template = get_template(template_id)
    if template is None:
        return _template_not_found(template_id)
    try:
        view = await registry.create_strategy(
            request.new_name, description=template.description, category=template.category, definition=template.definition
        )
    except StrategyBuilderError as exc:
        return JSONResponse(status_code=400, content={"error": str(exc)})
    await audit.log_strategy_event(request.new_name, "CREATED", {"from_template": template_id}, actor=current_user.username)
    return StrategyResponse.from_domain(view)
