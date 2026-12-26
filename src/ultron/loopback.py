"""Concurrent checks for local desktop services."""

import select
import socket
import time


def listening_ports(
    ports: list[int], wait_s: float = 0.25, *, ipv6: bool = False
) -> list[int]:
    """Which of these local ports something listens on. All are tried at once, and
    within wait_s: on Windows a closed port is refused only after about 2 seconds, so
    one by one 10 closed ports took over 20 seconds."""
    pending: dict[socket.socket, int] = {}
    found: set[int] = set()
    try:
        addresses = [(socket.AF_INET, "127.0.0.1")]
        if ipv6 and socket.has_ipv6:
            addresses.append((socket.AF_INET6, "::1"))
        for family, host in addresses:
            for port in ports:
                try:
                    sock = socket.socket(family, socket.SOCK_STREAM)
                except OSError:
                    if family == socket.AF_INET6:
                        break  # IPv6 disabled on this machine
                    raise
                pending[sock] = port
                sock.setblocking(False)
                sock.connect_ex((host, port))
        deadline = time.monotonic() + wait_s
        while pending and (left_s := deadline - time.monotonic()) > 0:
            _, writable, failed = select.select(
                [], list(pending), list(pending), left_s
            )
            for sock in set(writable) | set(failed):
                if sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0:
                    found.add(pending[sock])
                del pending[sock]
                sock.close()
    finally:
        for sock in pending:
            sock.close()
    return sorted(found)
