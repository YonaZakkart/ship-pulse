"""Validate registry callback URLs and pin HTTPS connections to public DNS results."""

import asyncio
import ipaddress
import re
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx

type Resolver = Callable[[str], Awaitable[list[str]]]
DNS_TIMEOUT = 2.0


class CallbackError(Exception):
    """Only fixed, non-sensitive error codes cross the callback boundary."""


@dataclass(frozen=True)
class PinnedCallback:
    url: httpx.URL
    hostname: str


async def resolve_addresses(hostname: str) -> list[str]:
    records = await asyncio.get_running_loop().getaddrinfo(
        hostname, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
    )
    return list(dict.fromkeys(str(record[4][0]) for record in records))


def callback_url(value: str) -> httpx.URL:
    try:
        if len(value) > 2048 or any(ord(c) <= 32 or ord(c) == 127 for c in value):
            raise ValueError
        if "\\" in value or "#" in value:
            raise ValueError
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port not in (None, 443)
        ):
            raise ValueError
        url = httpx.URL(value)
        hostname = url.raw_host.decode("ascii").rstrip(".").lower()
        if "." not in hostname or len(hostname) > 253:
            raise ValueError
        for label in hostname.split("."):
            if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label):
                raise ValueError
        try:
            ipaddress.ip_address(hostname)
        except ValueError:
            pass
        else:
            raise ValueError
        normalized = url.copy_with(host=hostname)
        if len(str(normalized)) > 2048:
            raise ValueError
        return normalized
    except (ValueError, httpx.InvalidURL) as error:
        raise CallbackError("invalid_callback_url") from error


async def pin_callback(value: str, resolver: Resolver = resolve_addresses) -> PinnedCallback:
    url = callback_url(value)
    hostname = url.raw_host.decode("ascii")
    try:
        async with asyncio.timeout(DNS_TIMEOUT):
            addresses = await resolver(hostname)
    except (OSError, TimeoutError) as error:
        raise CallbackError("callback_dns_unavailable") from error
    if not addresses or len(addresses) > 64:
        raise CallbackError("callback_dns_unavailable")
    validated = []
    for address in addresses:
        try:
            ip = ipaddress.ip_address(address)
        except ValueError as error:
            raise CallbackError("callback_nonpublic_address") from error
        if (
            not ip.is_global
            or ip.is_reserved
            or ip.is_multicast
            or "%" in address
            or (isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None)
        ):
            raise CallbackError("callback_nonpublic_address")
        validated.append(str(ip))
    return PinnedCallback(url.copy_with(host=validated[0]), hostname)
