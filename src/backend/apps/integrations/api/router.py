from uuid import UUID

from fastapi import APIRouter, status

from apps.integrations.api.deps import (
    IntegrationCommandServiceDep,
    IntegrationQueryServiceDep,
    McpTaskToolAdapterDep,
    TelegramBotServiceDep,
)
from apps.integrations.contracts import (
    ExternalLinkCreate,
    ExternalLinkMutationRead,
    ExternalUpdateReceipt,
    IntegrationProvidersRead,
    McpToolCall,
    McpToolName,
    McpToolResult,
    McpToolsRead,
    TelegramCommandResult,
    TelegramWebhookPayload,
    WebhookPayload,
)
from apps.tasks.domain import ExternalProvider

router = APIRouter(prefix="/integrations")


@router.get("/providers", response_model=IntegrationProvidersRead, tags=["integrations:read"])
async def list_providers(query_service: IntegrationQueryServiceDep) -> IntegrationProvidersRead:
    return await query_service.list_providers()


@router.get("/mcp/tools", response_model=McpToolsRead, tags=["mcp:read"])
async def list_mcp_tools(tool_adapter: McpTaskToolAdapterDep) -> McpToolsRead:
    return await tool_adapter.list_tools()


@router.post("/mcp/tools/{tool_name}/call", response_model=McpToolResult, tags=["mcp:write"])
async def call_mcp_tool(
    tool_name: McpToolName,
    payload: McpToolCall,
    tool_adapter: McpTaskToolAdapterDep,
) -> McpToolResult:
    return await tool_adapter.call_tool(tool_name, payload)


@router.post("/telegram/webhook", response_model=TelegramCommandResult, tags=["telegram:write"])
async def handle_telegram_webhook(
    payload: TelegramWebhookPayload,
    bot_service: TelegramBotServiceDep,
) -> TelegramCommandResult:
    return await bot_service.handle_message(payload)


@router.post(
    "/links", response_model=ExternalLinkMutationRead, status_code=status.HTTP_201_CREATED, tags=["integrations:write"]
)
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
