from uuid import UUID

from pydantic import BaseModel, Field

from apps.tasks.contracts import ExternalLinkRead
from apps.tasks.domain import ExternalProvider


class ExternalLinkCreate(BaseModel):
    task_id: UUID
    provider: ExternalProvider
    external_id: str = Field(min_length=1, max_length=300)
    external_url: str = Field(min_length=1, max_length=1000)
    external_snapshot: dict[str, object] = Field(default_factory=dict)


class PushTaskRequest(BaseModel):
    provider: ExternalProvider


class WebhookPayload(BaseModel):
    payload: dict[str, object] = Field(default_factory=dict)


class ExternalUpdateReceipt(BaseModel):
    provider: ExternalProvider
    external_id: str | None
    task_id: UUID | None
    accepted: bool


class IntegrationProviderRead(BaseModel):
    provider: ExternalProvider


class IntegrationProvidersRead(BaseModel):
    providers: tuple[IntegrationProviderRead, ...]


class ExternalLinkMutationRead(BaseModel):
    link: ExternalLinkRead


__all__ = [
    "ExternalLinkCreate",
    "ExternalLinkMutationRead",
    "ExternalUpdateReceipt",
    "IntegrationProviderRead",
    "IntegrationProvidersRead",
    "PushTaskRequest",
    "WebhookPayload",
]

