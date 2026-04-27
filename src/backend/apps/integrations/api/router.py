from uuid import UUID

from fastapi import APIRouter, status

from apps.integrations.api.deps import IntegrationCommandServiceDep, IntegrationQueryServiceDep
from apps.integrations.contracts import (
    ExternalLinkCreate,
    ExternalLinkMutationRead,
    ExternalUpdateReceipt,
    IntegrationProvidersRead,
    WebhookPayload,
)
from apps.tasks.domain import ExternalProvider

router = APIRouter(prefix="/integrations")


@router.get("/providers", response_model=IntegrationProvidersRead, tags=["integrations:read"])
async def list_providers(query_service: IntegrationQueryServiceDep) -> IntegrationProvidersRead:
    return await query_service.list_providers()


@router.post("/links", response_model=ExternalLinkMutationRead, status_code=status.HTTP_201_CREATED, tags=["integrations:write"])
async def create_external_link(
    payload: ExternalLinkCreate,
    command_service: IntegrationCommandServiceDep,
) -> ExternalLinkMutationRead:
    return await command_service.create_external_link(payload)


@router.post("/{provider}/tasks/{task_id}/push", response_model=ExternalLinkMutationRead, tags=["integrations:write"])
async def push_task_to_provider(
    provider: ExternalProvider,
    task_id: UUID,
    command_service: IntegrationCommandServiceDep,
) -> ExternalLinkMutationRead:
    return await command_service.push_task_to_provider(task_id, provider)


@router.post("/{provider}/tasks/{task_id}/update", response_model=ExternalLinkMutationRead, tags=["integrations:write"])
async def update_external_task(
    provider: ExternalProvider,
    task_id: UUID,
    command_service: IntegrationCommandServiceDep,
) -> ExternalLinkMutationRead:
    return await command_service.update_external_task(task_id, provider)


@router.post("/{provider}/webhook", response_model=ExternalUpdateReceipt, tags=["integrations:write"])
async def handle_webhook(
    provider: ExternalProvider,
    payload: WebhookPayload,
    command_service: IntegrationCommandServiceDep,
) -> ExternalUpdateReceipt:
    return await command_service.handle_webhook(provider, payload.payload)


__all__ = ["router"]

