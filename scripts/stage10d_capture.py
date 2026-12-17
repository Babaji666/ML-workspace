"""Capture model-free evidence from a caller-provided disposable API client."""

from urllib.parse import quote

from ml_workspace.intelligence import Evidence
from ml_workspace.intelligence_packets import PacketInput, PacketReply
from scripts.c3_claim_scoring import citation_audit

BASE = "/api/v1/intelligence/"


def capture_case(client, request, *, authorize):
    """Capture observations only. Authorization comes from the fixture manifest."""
    payload = PacketInput.model_validate({"version": 1, "request": request})
    response = client.post(BASE + "packet", json=payload.model_dump(mode="json"))
    reply = PacketReply.model_validate(response.raise_for_status().json())
    packet = reply.packet
    if (
        reply.trace is not None
        or packet.requested_mode != payload.request.mode
        or any(route.channel not in {"structured", "lexical"} for route in packet.routes)
    ):
        raise ValueError("Unexpected trace or execution mode in model-free evaluation.")

    seen = {}
    for evidence in (
        *packet.resolved,
        *packet.ambiguity,
        *packet.authority,
        *packet.support,
        *(item for route in packet.routes for item in route.items),
    ):
        if seen.setdefault(evidence.citation, evidence) != evidence:
            raise ValueError("Conflicting payloads for one citation.")

    def reopen(evidence):
        response = client.get(BASE + "evidence/" + quote(evidence.citation, safe=""))
        if response.status_code in {403, 404, 409, 410}:
            return None
        return Evidence.model_validate(response.raise_for_status().json())

    return {
        "packet": reply.model_dump(mode="json")["packet"],
        "citations": citation_audit(packet, reopen, authorize),
    }
