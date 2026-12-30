"""No test reaches the network. (Idea from the m_daily project: a test once reached a real exchange server.)"""
import socket
import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    real = socket.socket.connect

    def guard(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6) and str(address[0]) not in ("127.0.0.1", "::1", "localhost"):
            raise OSError("tests do not use the network")
        return real(sock, address)

    monkeypatch.setattr(socket.socket, "connect", guard)
