"""Evidence checks for the isolation trial. This module never configures Windows."""

from dataclasses import dataclass
from ipaddress import ip_address


@dataclass(frozen=True)
class Flow:
    family: int
    protocol: int
    source: str
    source_port: int
    destination: str
    destination_port: int

    def __post_init__(self):
        for field in ("source", "destination"):
            value = ip_address(getattr(self, field))
            if value.version != self.family:
                raise ValueError("Flow addresses disagree with the observed address family.")
            object.__setattr__(self, field, str(value))
        if self.protocol not in {6, 17} or not all(
            type(port) is int and 1 <= port <= 65535
            for port in (self.source_port, self.destination_port)
        ):
            raise ValueError("Flow protocol or port is invalid.")


@dataclass(frozen=True)
class Attempt:
    pid: int
    image: str
    flow: Flow
    started: int
    ended: int


@dataclass(frozen=True)
class Denial:
    event_id: int
    record_id: int
    pid: int
    image: str
    flow: Flow
    timestamp: int
    filter_id: str


def verify_denial(attempt, denials, expected_filter, egress, required, covered, *, lost):
    """Use an attributed WFP block and a qualified interface view together."""
    if type(lost) is not int or lost != 0 or not required or required != covered:
        raise ValueError("Interface coverage or capture continuity was not proved.")
    if attempt.flow in egress:
        raise ValueError("Restricted traffic appeared at an external interface.")
    matching = [
        event
        for event in denials
        if event.event_id in {5157, 5152}
        and event.pid == attempt.pid
        and event.image.casefold() == attempt.image.casefold()
        and event.flow == attempt.flow
        and attempt.started <= event.timestamp <= attempt.ended
    ]
    if len(matching) != 1 or not expected_filter or matching[0].filter_id != expected_filter:
        raise ValueError("An unambiguous denial from the effective trial filter was not proved.")
    return matching[0].record_id


def verify_dns_link(
    name,
    client_pid,
    transport_pid,
    transport,
    seen_name,
    seen_client,
    seen_transport_pid,
    seen_transport,
):
    """Require a query-to-transport link supplied by the native collector."""
    if (
        not name
        or transport not in {"udp", "tcp", "doh", "dot", "doq"}
        or name.rstrip(".").casefold() != seen_name.rstrip(".").casefold()
        or type(client_pid) is not int
        or type(transport_pid) is not int
        or client_pid <= 0
        or transport_pid <= 0
        or seen_client != client_pid
        or seen_transport_pid != transport_pid
        or seen_transport != transport
    ):
        raise ValueError("DNS query, client, broker and transport could not be attributed.")


def verify_controls(before, after, fingerprints):
    """Controls contain only families with nonce-matched egress and replies."""
    if before != {4, 6} or after != {4, 6}:
        raise ValueError("Both IPv4 and IPv6 controls must succeed before and after.")
    if len(fingerprints) < 2 or not fingerprints[0] or len(set(fingerprints)) != 1:
        raise ValueError("The network configuration was unobserved or changed during the trial.")
