#!/usr/bin/env python3
"""Regression test for submit requests while the pool has no block template.

Start monero-pool with a valid pool wallet/network but no reachable monerod so
that no block template has been received, then run:
    POOL_TEST_ADDRESS=<valid-address> python3 tests/test_submit_without_template.py

Optional settings: POOL_HOST (default 127.0.0.1), POOL_PORT (default 4242).
This is an integration test; it must not be run against a production pool.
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
        send_message(sock, {
            "id": 1,
            "method": "login",
            "params": {"login": ADDRESS, "pass": "no-template-test"},
        })

        # A no-template pool should not send a job nor close the connection.
        sock.settimeout(0.5)
        try:
            unexpected = sock.recv(4096)
        except socket.timeout:
            unexpected = b""
        if unexpected:
            raise AssertionError(
                "Expected no job while the pool has no block template; "
                f"received={unexpected.decode('utf-8', errors='replace')}"
            )
        sock.settimeout(TIMEOUT)

        # The zero UUID used to match the zero-initialized placeholder job,
        # whose block_template pointer was NULL.
        send_message(sock, {
            "id": 2,
            "method": "submit",
            "params": {
                "nonce": "00000000",
                "result": "0" * 64,
                "job_id": "0" * 32,
            },
        })
        receive_until(sock, b"cannot find job with job_id")

        send_message(sock, {"id": 3, "method": "keepalived"})
        receive_until(sock, b"KEEPALIVED")

    print("PASS: submit without a template is rejected; server connection stays alive.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
