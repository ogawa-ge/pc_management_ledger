"""CORS 許可一覧の解析。独立配布する Lambda・ECS で同じ契約を使用する。"""

from ipaddress import IPv4Address, IPv6Address
import re
from urllib.parse import urlsplit


_DEFAULT_PORTS = {"http": 80, "https": 443}
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def normalize_origin(value: str) -> str | None:
    value = value.strip(" ")
    if not value.isascii() or not value.isprintable() or any(c in value for c in " \\?#@%"):
        return None
    try:
        parts = urlsplit(value)
        host = parts.hostname
        if not host or parts.scheme not in _DEFAULT_PORTS or parts.path:
            return None
        port = parts.port
        if port == 0 or parts.netloc.endswith(":"):
            return None
        if "[" in parts.netloc:
            if not re.fullmatch(r"\[[0-9a-fA-F:.]+\](?::[0-9]+)?", parts.netloc):
                return None
            host = f"[{IPv6Address(host)}]"
        elif re.fullmatch(r"[0-9.]+", host):
            host = str(IPv4Address(host))
        elif len(host) > 253 or not all(_LABEL.fullmatch(label) for label in host.split(".")):
            return None
    except ValueError:
        return None

    suffix = f":{port}" if port and port != _DEFAULT_PORTS[parts.scheme] else ""
    return f"{parts.scheme}://{host}{suffix}"


def parse_allowed_origins(value: str | None) -> tuple[str, ...]:
    origins = (normalize_origin(item) for item in (value or "").split(","))
    return tuple(dict.fromkeys(origin for origin in origins if origin is not None))
