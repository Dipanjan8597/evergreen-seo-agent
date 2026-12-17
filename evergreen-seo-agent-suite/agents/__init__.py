"""Evergreen Multi-Site Agentic SEO & Monitoring Suite."""
import socket

# Force IPv4 on GitHub Actions runners (fixes Errno 101 Network is unreachable)
_orig_getaddrinfo = socket.getaddrinfo

def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    try:
        return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
    except socket.gaierror:
        return _orig_getaddrinfo(host, port, family, type, proto, flags)

socket.getaddrinfo = _ipv4_getaddrinfo
