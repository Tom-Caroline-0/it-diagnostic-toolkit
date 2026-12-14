"""Timestamped diagnostic report formatting and saving."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

_PRIVACY_NOTICE = (
    "This report may include technical information about this computer and network. "
    "Review it before sharing."
)
_ACRONYMS = {"cctv": "CCTV", "dns": "DNS", "http": "HTTP", "ip": "IP", "qa": "QA"}


def _humanize_key(key: str) -> str:
    """Format report keys for people while preserving common acronyms."""
    parts = key.split("_")
    if parts[-1:] == ["ms"]:
        parts = parts[:-1]
        suffix = " (ms)"
    else:
        suffix = ""
    label = " ".join(_ACRONYMS.get(part.lower(), part.capitalize()) for part in parts)
    return label + suffix


def make_report(results: dict[str, Any]) -> dict[str, Any]:
    """Wrap diagnostic results with a timezone-aware ISO 8601 timestamp."""
    return {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "privacy_notice": _PRIVACY_NOTICE,
        "diagnostics": results,
    }


def format_text_report(report: dict[str, Any]) -> str:
    """Create an easy-to-read text report from nested diagnostic data."""
    lines = ["IT Diagnostic Toolkit Report", "=" * 28, f"Generated: {report.get('generated_at', 'Unknown')}", ""]

    def add_value(label: str, value: Any, indent: int = 0) -> None:
        prefix = " " * indent
        if isinstance(value, dict):
            lines.append(f"{prefix}{label}:")
            for key, nested in value.items():
                add_value(_humanize_key(key), nested, indent + 2)
        elif isinstance(value, list):
            rendered = ", ".join(str(item) for item in value) if value else "None"
            lines.append(f"{prefix}{label}: {rendered}")
        else:
            lines.append(f"{prefix}{label}: {value if value is not None else 'Not available'}")

    for section, values in report.get("diagnostics", {}).items():
        add_value(_humanize_key(section), values)
        lines.append("")
    lines.extend([
        f"Privacy note: {report.get('privacy_notice', _PRIVACY_NOTICE)}",
    ])
    return "\n".join(lines) + "\n"


def save_reports(report: dict[str, Any], directory: Path | str = Path("reports")) -> tuple[Path, Path]:
    """Save paired TXT and JSON reports in the requested directory."""
    output_dir = Path(directory)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S_%f")
    text_path = output_dir / f"diagnostic_report_{timestamp}.txt"
    json_path = output_dir / f"diagnostic_report_{timestamp}.json"
    text_path.write_text(format_text_report(report), encoding="utf-8")
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return text_path, json_path
