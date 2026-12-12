"""A fixed ACP reply, signed with the same identity across process restarts."""

from uuid import UUID

from uagents_core.contrib.protocols.chat import (
    ChatAcknowledgement,
    ChatMessage,
    EndSessionContent,
    TextContent,
)
from uagents_core.envelope import Envelope
from uagents_core.identity import Identity
from uagents_core.models import Model

REPLIES = {
    "en": "ShipPulse connection check passed. Live audits are not enabled yet.",
    "es": "Conexión con ShipPulse verificada. Las auditorías reales aún no están habilitadas.",
}


def fixed_reply(text: str) -> str:
    """Recognize explicit language requests and a small Spanish greeting vocabulary."""
    text = text.casefold().strip()
    if text.startswith("en:"):
        return REPLIES["en"]
    spanish = text.startswith("es:") or any(
        word in text.split() for word in ("hola", "español", "espanol", "audita", "gracias")
    )
    return REPLIES["es" if spanish else "en"]


def signed_envelope(
    identity: Identity, destination: str, session: UUID, message: Model
) -> Envelope:
    envelope = Envelope(
        version=1,
        sender=identity.address,
        target=destination,
        session=session,
        schema_digest=Model.build_schema_digest(message),
    )
    envelope.encode_payload(message.model_dump_json())
    envelope.sign(identity)
    return envelope


def responses(identity: Identity, incoming: Envelope, message: ChatMessage) -> list[Envelope]:
    text = " ".join(item.text for item in message.content if isinstance(item, TextContent))
    acknowledgement = ChatAcknowledgement(acknowledged_msg_id=message.msg_id)
    reply = ChatMessage(
        content=[
            TextContent(type="text", text=fixed_reply(text)),
            EndSessionContent(type="end-session"),
        ]
    )
    return [
        signed_envelope(identity, incoming.sender, incoming.session, acknowledgement),
        signed_envelope(identity, incoming.sender, incoming.session, reply),
    ]
