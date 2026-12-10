"""Bounded, read-only network verification for explicit offline sessions."""

import ctypes as ct
import ipaddress
import queue
import secrets
import sys
import threading
import time
from dataclasses import dataclass

POLL_SECONDS = 0.25
PROBE_TIMEOUT = 0.5
READINESS_SECONDS = 60
LIMIT = 4096


@dataclass(frozen=True)
class Snapshot:
    connected: bool
    routes: tuple
    resolvers: tuple
    path: str = "full"
    reason: str | None = None
    inventory: tuple = ()

    @property
    def verdict(self):
        if self.reason in {"conflicting_evidence", "unknown_interface"}:
            return "inconclusive"
        return "rejected" if self.connected or self.routes else "offline-ready"


REASONS = {
    "default_route": "Disconnect the network connection with an IPv4 or IPv6 default route.",
    "physical_link": "Disconnect active physical network connections.",
    "active_ip_interface": "Disconnect active Wi-Fi, Ethernet, VPN or virtual network connections.",
    "non_loopback_route": "Disconnect the network connection providing a non-loopback IP route.",
    "conflicting_evidence": "Network verification is inconclusive. Retry after connections settle.",
    "unknown_interface": "Network verification is inconclusive. Check active adapters.",
}


@dataclass(frozen=True)
class Interface:
    index: int
    kind: int
    status: int
    hardware: bool
    is_filter: bool


def classify_network(links, ip, adapters, routes):
    for luid, index, family, length in routes:
        if (
            luid not in links
            or links[luid].index != index
            or family not in {2, 23}
            or not 0 <= length <= (32 if family == 2 else 128)
        ):
            return "conflicting_evidence"

    bound = {}
    for (luid, family), (index, connected) in ip.items():
        link = links.get(luid)
        if link is None or link.index != index or family not in {2, 23} or link.is_filter:
            return "conflicting_evidence"
        bound.setdefault(luid, set()).add(family)
        if connected and link.kind != 24:
            return "active_ip_interface"

    for luid, (kind, status, families, _) in adapters.items():
        link = links.get(luid)
        if link is None or (kind, status) != (link.kind, link.status):
            return "conflicting_evidence"
        if set(families) != bound.get(luid, set()):
            return "conflicting_evidence"

    for luid, index, family, _ in routes:
        link = links[luid]
        if link.kind == 24:
            if family not in bound.get(luid, set()):
                return "conflicting_evidence"
        elif link.status not in {2, 6, 7} or ip.get((luid, family)) != (index, False):
            return "non_loopback_route"
    if not any(
        luid in adapters and link.kind == 24 and link.status == 1 and luid in bound
        for luid, link in links.items()
    ):
        return "conflicting_evidence"
    for luid, link in links.items():
        if link.kind == 24:
            continue
        if link.status not in {1, 2, 3, 5, 6, 7}:
            return "unknown_interface"
        if link.status != 1:
            continue
        if link.hardware:
            return "physical_link"
        if luid in bound:
            return "active_ip_interface"
        if luid not in adapters or (not link.is_filter and link.kind != 6):
            return "unknown_interface"
    return None


def consistent_inventory(before, after):
    if before != after:
        raise OSError("Network inventory changed during verification.")


def measurement_matches(path, verdict, observations):
    return len(observations) == 1 and observations.get((path, verdict), 0) > 0


class OfflineGuard:
    def __init__(self, probe, timeout=PROBE_TIMEOUT):
        self.probe = probe
        self.timeout = timeout
        self.lock = threading.Lock()
        self.worker_slot = threading.Lock()
        self.lease = None

        self.requests = queue.Queue(maxsize=1)
        self.worker = None
        self.closed = threading.Event()

    def _run(self):
        while True:
            reply = self.requests.get()
            if reply is None:
                return
            try:
                value = self.probe()
            except Exception:
                value = None
            self.worker_slot.release()
            reply.put(value)
            if self.closed.is_set():
                return

    def close(self):
        self.closed.set()
        if self.worker:
            try:
                self.requests.put_nowait(None)
            except queue.Full:
                pass
            self.worker.join(self.timeout)

    def sample(self):
        deadline = time.perf_counter() + self.timeout
        if self.closed.is_set() or not self.worker_slot.acquire(blocking=False):
            raise RuntimeError(
                "Network verification is inconclusive. Check adapter status and retry."
            )
        reply = queue.Queue(maxsize=1)
        if self.worker is None:
            self.worker = threading.Thread(target=self._run, daemon=True)
            self.worker.start()
        try:
            self.requests.put_nowait(reply)
            result = reply.get(timeout=max(0, deadline - time.perf_counter()))
        except (queue.Empty, queue.Full):
            result = None
        if time.perf_counter() >= deadline or not isinstance(result, Snapshot):
            raise RuntimeError(
                "Network verification is inconclusive. Check adapter status and retry."
            )
        return result

    def arm(self):
        with self.lock:
            self.lease = None
            snapshot = self.sample()
            if snapshot.verdict != "offline-ready":
                raise RuntimeError(
                    REASONS.get(
                        snapshot.reason, "Disconnect your network before verifying this session."
                    )
                )
            token = secrets.token_urlsafe(24)
            self.lease = token, snapshot, time.monotonic() + READINESS_SECONDS
            return token

    def check(self, token, *, for_start=False):
        with self.lock:
            if self.lease is None or token != self.lease[0]:
                raise RuntimeError("Offline verification is required for this session.")
            if for_start and time.monotonic() >= self.lease[2]:
                self.lease = None
                raise RuntimeError("Offline verification expired. Verify again while disconnected.")
            try:
                if self.sample() != self.lease[1]:
                    raise RuntimeError("Network state changed. Verify again while disconnected.")
            except RuntimeError:
                self.lease = None
                raise

    def revoke(self, token):
        with self.lock:
            if self.lease is not None and self.lease[0] == token:
                self.lease = None


class SocketAddress(ct.Structure):
    _fields_ = [("pointer", ct.c_void_p), ("length", ct.c_int)]


class Address(ct.Structure):
    _fields_ = [("header", ct.c_uint64), ("next", ct.c_void_p), ("address", SocketAddress)]


class Adapter(ct.Structure):
    _fields_ = [
        ("header", ct.c_uint64),
        ("next", ct.c_void_p),
        ("name", ct.c_char_p),
        ("unicast", ct.c_void_p),
        ("anycast", ct.c_void_p),
        ("multicast", ct.c_void_p),
        ("dns", ct.c_void_p),
        ("suffix", ct.c_wchar_p),
        ("description", ct.c_wchar_p),
        ("friendly", ct.c_wchar_p),
        ("physical", ct.c_ubyte * 8),
        ("physical_size", ct.c_uint32),
        ("flags", ct.c_uint32),
        ("mtu", ct.c_uint32),
        ("kind", ct.c_uint32),
        ("status", ct.c_uint32),
        ("ipv6_index", ct.c_uint32),
        ("zones", ct.c_uint32 * 16),
        ("prefix", ct.c_void_p),
        ("speeds", ct.c_uint64 * 2),
        ("wins", ct.c_void_p),
        ("gateway", ct.c_void_p),
        ("metrics", ct.c_uint32 * 2),
        ("luid", ct.c_uint64),
    ]


class Route(ct.Structure):
    # SOCKADDR_INET is a 28-byte union aligned to four bytes.
    _fields_ = [
        ("luid", ct.c_uint64),
        ("index", ct.c_uint32),
        ("prefix", ct.c_uint32 * 7),
        ("length", ct.c_uint8),
        ("next_hop", ct.c_uint32 * 7),
        ("site_prefix_length", ct.c_uint8),
        ("lifetimes", ct.c_uint32 * 2),
        ("metric", ct.c_uint32),
        ("protocol", ct.c_uint32),
        ("flags", ct.c_uint8 * 4),
        ("age", ct.c_uint32),
        ("origin", ct.c_uint32),
    ]


class RouteTable(ct.Structure):
    _fields_ = [("count", ct.c_uint32), ("first", Route)]


def linked(pointer, kind, buffer):
    low, high = ct.addressof(buffer), ct.addressof(buffer) + ct.sizeof(buffer)
    seen = set()
    while pointer:
        if pointer in seen or len(seen) >= LIMIT or not low <= pointer <= high - ct.sizeof(kind):
            raise OSError("Invalid network adapter table.")
        seen.add(pointer)
        item = kind.from_address(pointer)
        yield item
        pointer = item.next


def socket_address(address, buffer):
    start = ct.addressof(buffer)
    length = address.length
    if length not in {16, 28} or not start <= (address.pointer or 0) <= (
        start + ct.sizeof(buffer) - length
    ):
        raise OSError("Unexpected resolver address.")
    data = ct.string_at(address.pointer, length)
    family = int.from_bytes(data[:2], "little")
    if family == 2 and length == 16:
        return str(ipaddress.ip_address(data[4:8]))
    if family == 23 and length == 28:
        return (
            str(ipaddress.ip_address(data[8:24])) + "%" + str(int.from_bytes(data[24:28], "little"))
        )
    raise OSError("Unknown resolver address family.")


_local = threading.local()


def adapter_buffer(enumerate_addresses, capacity):
    size = ct.c_uint32(capacity)
    for _ in range(3):
        if not 0 < size.value <= 1024 * 1024:
            raise OSError("Network adapter snapshot exceeded its budget.")
        buffer = ct.create_string_buffer(size.value)
        code = enumerate_addresses(0, 0x107, None, buffer, ct.byref(size))
        if code == 0:
            return buffer
        if code != 111:
            raise OSError(f"Network adapter snapshot failed ({code}).")
    else:
        raise OSError("Network adapter snapshot did not stabilize.")


U32 = ct.c_uint32
U64 = ct.c_uint64


class LinkRow(ct.Structure):
    _fields_ = [
        ("luid", U64),
        ("index", U32),
        ("guid", U32 * 4),
        ("alias", ct.c_wchar * 257),
        ("description", ct.c_wchar * 257),
        ("physical_size", U32),
        ("physical_addresses", ct.c_uint8 * 64),
        ("mtu", U32),
        ("kind", U32),
        ("media_properties", U32 * 5),
        ("flags", ct.c_uint8),
        ("status", U32),
        ("admin_status", U32),
        ("media_status", U32),
        ("network_guid", U32 * 4),
        ("connection_type", U32),
        ("counters", U64 * 20),
    ]


class IpRow(ct.Structure):
    _fields_ = [
        ("family", ct.c_uint16),
        ("luid", U64),
        ("index", U32),
        ("reassembly", U32),
        ("identifier", U64),
        ("intervals", U32 * 2),
        ("options", ct.c_uint8 * 9),
        ("discovery_and_timers", U32 * 7),
        ("zones", U32 * 16),
        ("site_metric_mtu", U32 * 3),
        ("connected", ct.c_uint8),
        ("support", ct.c_uint8 * 3),
        ("reachable_time", U32),
        ("offload_and_disable", ct.c_uint8 * 3),
    ]


def validate_layout():
    # Windows SDK 10.0.26100 netioapi.h and iptypes.h, 64-bit Windows ABI.
    layout = (
        ct.sizeof(ct.c_void_p),
        Adapter.flags.offset,
        Adapter.luid.offset,
        ct.sizeof(LinkRow),
        LinkRow.flags.offset,
        LinkRow.status.offset,
        ct.sizeof(IpRow),
        IpRow.connected.offset,
        ct.sizeof(Route),
        Route.length.offset,
    )
    if layout != (8, 92, 224, 1352, 1152, 1156, 168, 156, 104, 40):
        raise OSError("Unsupported Windows network structure layout.")


def native_rows(api, function, kind, arguments, convert):
    class Table(ct.Structure):
        _fields_ = [("count", U32), ("first", kind)]

    call = getattr(api, function)
    call.argtypes = (*([ct.c_uint16] if arguments else []), ct.POINTER(ct.c_void_p))
    handle = ct.c_void_p()
    code = call(*arguments, ct.byref(handle))
    if code or not handle.value:
        raise OSError("Native network table unavailable.")
    try:
        count = Table.from_address(handle.value).count
        if count > LIMIT:
            raise OSError("Network table exceeded its budget.")
        rows = (kind * count).from_address(handle.value + Table.first.offset)
        return tuple(convert(row) for row in rows)
    finally:
        api.FreeMibTable(handle)


def unique_table(pairs):
    result = {}
    for key, value in pairs:
        if key in result or not key or (isinstance(key, tuple) and not key[0]):
            raise OSError("Ambiguous network interface identity.")
        result[key] = value
    return result


def read_links(api):
    return unique_table(
        native_rows(
            api,
            "GetIfTable2",
            LinkRow,
            (),
            lambda r: (
                r.luid,
                Interface(r.index, r.kind, r.status, bool(r.flags & 5), bool(r.flags & 2)),
            ),
        )
    )


def read_ip(api):
    return unique_table(
        native_rows(
            api,
            "GetIpInterfaceTable",
            IpRow,
            (0,),
            lambda r: ((r.luid, r.family), (r.index, bool(r.connected))),
        )
    )


def read_routes(api):
    return tuple(
        sorted(
            native_rows(
                api,
                "GetIpForwardTable2",
                Route,
                (0,),
                lambda r: (
                    r.luid,
                    r.index,
                    r.prefix[0] & 0xFFFF,
                    r.length,
                    bytes(r.prefix),
                    bytes(r.next_hop),
                ),
            )
        )
    )


def read_adapters(api, ip):
    buffer = adapter_buffer(api.GetAdaptersAddresses, getattr(_local, "capacity", 65536))
    _local.capacity = len(buffer)
    pairs = []
    for adapter in linked(ct.addressof(buffer), Adapter, buffer):
        length = adapter.header & 0xFFFFFFFF
        if (
            not ct.sizeof(Adapter)
            <= length
            <= len(buffer) + ct.addressof(buffer) - ct.addressof(adapter)
        ):
            raise OSError("Invalid native adapter size.")
        families = tuple(f for f, flag in ((2, 128), (23, 256)) if adapter.flags & flag)
        indices = {2: adapter.header >> 32, 23: adapter.ipv6_index}
        if any(
            (adapter.luid, family) not in ip or ip[adapter.luid, family][0] != indices[family]
            for family in families
        ):
            raise OSError("Adapter IP identity did not match the IP interface table.")
        dns = tuple(
            socket_address(entry.address, buffer) for entry in linked(adapter.dns, Address, buffer)
        )
        pairs.append((adapter.luid, (adapter.kind, adapter.status, families, dns)))
    return unique_table(pairs)


def windows_snapshot():
    if sys.platform != "win32":
        raise OSError("Offline verification requires Windows.")
    api = getattr(_local, "api", None)
    if api is None:
        validate_layout()
        api = ct.WinDLL("iphlpapi")
        api.GetAdaptersAddresses.argtypes = (
            U32,
            U32,
            ct.c_void_p,
            ct.c_void_p,
            ct.POINTER(U32),
        )
        api.FreeMibTable.argtypes = (ct.c_void_p,)
        _local.api = api
    routes = read_routes(api)
    if any(row[3] == 0 for row in routes):
        return Snapshot(True, (), (), "early", "default_route")
    links, ip = read_links(api), read_ip(api)
    adapters = read_adapters(api, ip)
    consistent_inventory((links, ip, routes), (read_links(api), read_ip(api), read_routes(api)))
    reason = classify_network(links, ip, adapters, [row[:4] for row in routes])
    if reason is not None:
        return Snapshot(True, (), (), reason=reason)
    return Snapshot(
        False,
        (),
        tuple(sorted(adapters.items())),
        inventory=(tuple(sorted(links.items())), tuple(sorted(ip.items())), routes),
    )
