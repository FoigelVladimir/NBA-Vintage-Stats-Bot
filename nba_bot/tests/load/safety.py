"""Fail-closed socket boundary for an offline stand."""
import ipaddress
import socket


def is_loopback(host) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost"


def install_firewall() -> None:
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_lookup = socket.getaddrinfo

    def connect(sock, address):
        if not isinstance(address, tuple) or not is_loopback(address[0]):
            raise PermissionError("External network forbidden by load stand")
        return original_connect(sock, address)

    def connect_ex(sock, address):
        if not isinstance(address, tuple) or not is_loopback(address[0]):
            raise PermissionError("External network forbidden by load stand")
        return original_connect_ex(sock, address)

    def lookup(host, *args, **kwargs):
        if host is not None and not is_loopback(host):
            raise PermissionError("External DNS forbidden by load stand")
        return original_lookup(host, *args, **kwargs)

    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex
    socket.getaddrinfo = lookup
