#!/usr/bin/env python3
"""Integration regression test for repeated Stratum login on one TCP socket.

Run against a configured monero-pool instance with a valid address:
    POOL_TEST_ADDRESS=<valid-address> python3 tests/test_duplicate_login.py

Optional settings: POOL_HOST (default 127.0.0.1), POOL_PORT (default 4242).
The pool must accept the supplied address and its network type.
"""
import json
import os
import socket
import sys

HOST = os.environ.get("POOL_HOST", "127.0.0.1")
PORT = int(os.environ.get("POOL_PORT", "4242"))
ADDRESS = os.environ.get("POOL_TEST_ADDRESS", "")
TIMEOUT = 5.0


def send_message(sock: socket.socket, message: dict) -> None:
    payload = json.dumps(message, separators=(",", ":")).encode("utf-8") + b"\n"
    sock.sendall(payload)


def receive_until(sock: socket.socket, expected: bytes) -> bytes:
    received = bytearray()
    while expected not in received:
        chunk = sock.recv(4096)
        if not chunk:
            raise AssertionError(
                f"server closed before {expected!r}; "
                f"received={received.decode('utf-8', errors='replace')}"
            )
        received.extend(chunk)
    return bytes(received)


def main() -> int:
    if not ADDRESS:
        print("Set POOL_TEST_ADDRESS to a valid address for the pool network.", file=sys.stderr)
        return 2

    with socket.create_connection((HOST, PORT), timeout=TIMEOUT) as sock:
        sock.settimeout(TIMEOUT)
        login = {
            "id": 1,
            "method": "login",
            "params": {"login": ADDRESS, "pass": "duplicate-login-test"},
        }
        send_message(sock, login)
        send_message(sock, dict(login, id=2))
        receive_until(sock, b"Already logged in")

        # A rejected re-login must not disconnect the authenticated client.
        send_message(sock, {"id": 3, "method": "keepalived"})
        receive_until(sock, b"KEEPALIVED")

    print("PASS: duplicate login rejected; connection remains usable.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
