"""Safe, bounded network checks for an individual host or domain."""

from __future__ import annotations

import ipaddress
import math
import platform
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

COMMON_DOMAINS = ("example.com", "github.com", "python.org")
_HOST_LABEL = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")


def validate_host_or_ip(value: str) -> str:
    """Validate one IP address or a DNS hostname; reject options and paths."""
    candidate = value.strip().rstrip(".")
    if not candidate or len(candidate) > 253:
        raise ValueError("Enter a hostname or IP address (up to 253 characters).")
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        labels = candidate.split(".")
        if any(not _HOST_LABEL.fullmatch(label) for label in labels):
            raise ValueError("Enter a valid hostname such as example.com or a valid IP address.")
        return candidate


def _bounded_timeout(value: float, maximum: float) -> float | None:
    """Return a finite positive timeout, capped to keep checks responsive."""
    try:
        timeout = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(timeout) or timeout <= 0:
        return None
    return min(timeout, maximum)


def test_internet_connectivity(timeout: float = 5.0) -> dict[str, object]:
    """Make one bounded HTTPS HEAD request and report reachability and latency."""
    url = "https://example.com/"
    timeout = _bounded_timeout(timeout, 30.0)
    if timeout is None:
        return {
            "connected": False,
            "target": url,
            "response_time_ms": None,
            "check_duration_ms": None,
            "http_status": None,
            "message": "Connection check requires a finite, positive timeout.",
        }
    started = time.perf_counter()
    try:
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "IT-Diagnostic-Toolkit/1.0"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status_code = getattr(response, "status", None)
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        return {
            "connected": True,
            "target": url,
            "response_time_ms": elapsed,
            "check_duration_ms": elapsed,
            "http_status": status_code,
            "message": "HTTPS endpoint responded.",
        }
    except urllib.error.HTTPError as exc:
        # An HTTP response, including an error page, confirms the host was reached.
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        return {
            "connected": True,
            "target": url,
            "response_time_ms": elapsed,
            "check_duration_ms": elapsed,
            "http_status": exc.code,
            "message": "HTTPS endpoint responded with an HTTP error status.",
        }
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return {
            "connected": False,
            "target": url,
            "response_time_ms": None,
            "check_duration_ms": round((time.perf_counter() - started) * 1000, 2),
            "http_status": None,
            "message": f"Connection failed: {exc}",
        }


def resolve_domain(domain: str) -> dict[str, object]:
    """Resolve one hostname and return its unique IPv4/IPv6 addresses."""
    try:
        hostname = validate_host_or_ip(domain)
        # DNS diagnostics are intended for names; a valid IP is simply returned.
        try:
            ipaddress.ip_address(hostname)
            return {"domain": hostname, "resolved": True, "addresses": [hostname], "message": "Input is already an IP address."}
        except ValueError:
            pass
        records = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
        addresses = sorted({record[4][0] for record in records})
        return {"domain": hostname, "resolved": bool(addresses), "addresses": addresses, "message": "Resolved successfully." if addresses else "No addresses were returned."}
    except ValueError as exc:
        return {"domain": domain, "resolved": False, "addresses": [], "message": str(exc)}
    except (socket.gaierror, OSError) as exc:
        return {"domain": domain, "resolved": False, "addresses": [], "message": f"DNS lookup failed: {exc}"}


def _local_ip() -> str | None:
    """Ask the OS routing table for the selected local IPv4 address; send no data."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    except OSError:
        return None
    try:
        sock.connect(("192.0.2.1", 9))  # TEST-NET address; UDP connect sends no packet.
        address = sock.getsockname()[0]
        return address if not address.startswith("127.") else None
    except OSError:
        return None
    finally:
        sock.close()


def _windows_default_gateway() -> str | None:
    """Read the Windows IPv4 route table using a fixed, read-only command."""
    try:
        result = subprocess.run(
            ["route", "print", "-4"], capture_output=True, text=True,
            timeout=5, check=False, shell=False, errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    route_pattern = re.compile(
        r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+"
        r"(\d{1,3}(?:\.\d{1,3}){3})\s+"
        r"(\d{1,3}(?:\.\d{1,3}){3})\s+(\d+)\s*$",
        re.MULTILINE,
    )
    candidates: list[tuple[int, str]] = []
    for match in route_pattern.finditer(result.stdout):
        gateway = match.group(1)
        try:
            if ipaddress.IPv4Address(gateway).is_unspecified is False:
                candidates.append((int(match.group(3)), gateway))
        except ipaddress.AddressValueError:
            continue
    return min(candidates)[1] if candidates else None


def _linux_default_gateway() -> str | None:
    """Read Linux's proc route table when available (no command is executed)."""
    try:
        lines = Path("/proc/net/route").read_text(encoding="ascii").splitlines()[1:]
        for line in lines:
            fields = line.split()
            if len(fields) >= 4 and fields[1] == "00000000" and int(fields[3], 16) & 0x2:
                return str(ipaddress.IPv4Address(bytes.fromhex(fields[2])[::-1]))
    except (OSError, ValueError, IndexError):
        return None
    return None


def collect_network_info() -> dict[str, str | None]:
    """Return the best-effort local IPv4 address and default gateway."""
    system = platform.system().lower()
    gateway = _windows_default_gateway() if system == "windows" else _linux_default_gateway() if system == "linux" else None
    return {"local_ip": _local_ip(), "default_gateway": gateway}


def ping_host(target: str, timeout: float = 4.0) -> dict[str, object]:
    """Send exactly one ping to a validated host, with no shell invocation."""
    try:
        host = validate_host_or_ip(target)
    except ValueError as exc:
        return {"target": target, "reachable": False, "response_time_ms": None, "check_duration_ms": None, "message": str(exc)}

    timeout = _bounded_timeout(timeout, 10.0)
    if timeout is None:
        return {"target": host, "reachable": False, "response_time_ms": None, "check_duration_ms": None, "message": "Ping requires a finite, positive timeout."}

    operating_system = platform.system().lower()
    timeout_ms = max(100, int(timeout * 1000))
    if operating_system == "windows":
        command = ["ping", "-n", "1", "-w", str(timeout_ms), host]
    elif operating_system == "darwin":
        # BSD/macOS ping expresses its reply wait in milliseconds.
        command = ["ping", "-c", "1", "-W", str(timeout_ms), host]
    else:
        # Linux ping expresses -W in seconds.
        command = ["ping", "-c", "1", "-W", str(max(1, int(timeout))), host]
    started = time.perf_counter()
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout + 2, check=False, shell=False, errors="replace")
        duration = round((time.perf_counter() - started) * 1000, 2)
        output = f"{result.stdout}\n{result.stderr}"
        latency_match = re.search(r"\btime\s*[=<]\s*(\d+(?:[.,]\d+)?)\s*ms\b", output, re.IGNORECASE)
        latency = float(latency_match.group(1).replace(",", ".")) if latency_match else None
        return {
            "target": host,
            "reachable": result.returncode == 0,
            "response_time_ms": latency if result.returncode == 0 else None,
            "check_duration_ms": duration,
            "message": "Host responded to ping." if result.returncode == 0 else "No ping reply was received (the host or network may block ICMP).",
        }
    except FileNotFoundError:
        return {"target": host, "reachable": False, "response_time_ms": None, "check_duration_ms": None, "message": "The ping utility is not available on this system."}
    except subprocess.TimeoutExpired:
        return {"target": host, "reachable": False, "response_time_ms": None, "check_duration_ms": None, "message": "Ping timed out."}
    except OSError as exc:
        return {"target": host, "reachable": False, "response_time_ms": None, "check_duration_ms": None, "message": f"Ping could not be run: {exc}"}
