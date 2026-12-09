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
            raise RuntimeError("Network verification is inconclusive.")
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
            raise RuntimeError("Network verification is inconclusive.")
        return result

    def arm(self):
        with self.lock:
            self.lease = None
            snapshot = self.sample()
            if snapshot.connected or snapshot.routes:
                raise RuntimeError("Disconnect your network before verifying this session.")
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


def windows_snapshot():
    if sys.platform != "win32":
        raise OSError("Offline verification requires Windows.")
    ip_helper = ct.WinDLL("iphlpapi")
    ip_helper.GetAdaptersAddresses.argtypes = (
        ct.c_uint32,
        ct.c_uint32,
        ct.c_void_p,
        ct.c_void_p,
        ct.POINTER(ct.c_uint32),
    )
    # A default route alone forbids generation. Only a full snapshot can allow it.
    routes = default_routes(ip_helper)
    if routes:
        return Snapshot(True, routes, ())
    buffer = adapter_buffer(ip_helper.GetAdaptersAddresses, getattr(_local, "capacity", 65536))
    _local.capacity = len(buffer)
    adapters = list(linked(ct.addressof(buffer), Adapter, buffer))
    if not any(adapter.kind == 24 and adapter.status == 1 for adapter in adapters):
        raise OSError("Loopback interface could not be verified.")
    connected = any(adapter.kind != 24 and adapter.status == 1 for adapter in adapters)
    resolvers = tuple(
        sorted(
            (
                adapter.ipv6_index,
                tuple(
                    socket_address(item.address, buffer)
                    for item in linked(adapter.dns, Address, buffer)
                ),
            )
            for adapter in adapters
        )
    )
    routes = default_routes(ip_helper)
    return Snapshot(connected, routes, resolvers)


def default_routes(ip_helper):
    ip_helper.GetIpForwardTable2.argtypes = (ct.c_uint16, ct.POINTER(ct.c_void_p))
    ip_helper.FreeMibTable.argtypes = (ct.c_void_p,)
    handle = ct.c_void_p()
    code = ip_helper.GetIpForwardTable2(0, ct.byref(handle))
    if code or not handle.value:
        raise OSError(f"Network route snapshot failed ({code}).")
    try:
        table = RouteTable.from_address(handle.value)
        if table.count > LIMIT:
            raise OSError("Route table exceeded its budget.")
        first = handle.value + RouteTable.first.offset
        rows = (Route * table.count).from_address(first)
        return tuple(sorted((row.index, row.prefix[0] & 0xFFFF) for row in rows if row.length == 0))
    finally:
        ip_helper.FreeMibTable(handle)
