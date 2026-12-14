"""Beginner-friendly command-line menu for IT diagnostics."""

from __future__ import annotations

from typing import Any, Callable

from .network import COMMON_DOMAINS, collect_network_info, ping_host, resolve_domain, test_internet_connectivity
from .reports import format_text_report, make_report, save_reports
from .system_info import collect_system_info


def run_all_diagnostics() -> dict[str, Any]:
    """Run the standard local, internet, and common-domain checks."""
    diagnostics: tuple[tuple[str, Callable[[], Any]], ...] = (
        ("system_information", collect_system_info),
        ("internet_connectivity", test_internet_connectivity),
        ("network_information", collect_network_info),
        ("dns_diagnostics", lambda: {domain: resolve_domain(domain) for domain in COMMON_DOMAINS}),
    )
    results: dict[str, Any] = {}
    for name, diagnostic in diagnostics:
        try:
            results[name] = diagnostic()
        except Exception as exc:
            # Preserve results from other checks if one platform-specific check fails.
            results[name] = {"error": f"Diagnostic failed: {exc}"}
    return results


def _show_report(results: dict[str, Any]) -> None:
    print(format_text_report(make_report(results)))


def main() -> None:
    """Run the interactive diagnostic menu until the user exits."""
    results: dict[str, Any] = {}
    actions: dict[str, tuple[str, Callable[[], Any]]] = {
        "1": ("system_information", collect_system_info),
        "2": ("internet_connectivity", test_internet_connectivity),
        "3": ("dns_diagnostics", lambda: {domain: resolve_domain(domain) for domain in COMMON_DOMAINS}),
        "4": ("network_information", collect_network_info),
    }
    print("IT Diagnostic Toolkit")
    print("This tool performs read-only checks. It does not scan networks or change system settings.")
    while True:
        print("\nChoose an option:")
        print("  1. System information")
        print("  2. Internet connectivity")
        print("  3. DNS diagnostics (example.com, github.com, python.org)")
        print("  4. Local network information")
        print("  5. Ping one IP address or hostname")
        print("  6. Run all diagnostics")
        print("  7. Save TXT and JSON reports")
        print("  8. Exit")
        try:
            choice = input("Enter 1-8: ").strip()
        except EOFError:
            print("\nInput closed. Goodbye.")
            return

        if choice in actions:
            key, action = actions[choice]
            try:
                results[key] = action()
            except Exception as exc:  # Keep a failed check visible and let the menu continue.
                results[key] = {"error": str(exc)}
            _show_report({key: results[key]})
        elif choice == "5":
            target = input("Enter one hostname or IP address: ")
            ping_result = ping_host(target)
            results.setdefault("ping_tests", []).append(ping_result)
            _show_report({"ping_test": ping_result})
        elif choice == "6":
            try:
                results.update(run_all_diagnostics())
            except Exception as exc:
                results["run_all_error"] = str(exc)
            _show_report(results)
        elif choice == "7":
            if not results:
                print("Run at least one diagnostic before saving a report.")
                continue
            print("Reports may contain technical information about your computer and network.")
            print("Review them before sharing. Saving creates files in the reports folder.")
            try:
                txt_path, json_path = save_reports(make_report(results))
                print(f"TXT report:  {txt_path}")
                print(f"JSON report: {json_path}")
            except OSError as exc:
                print(f"Could not save the reports: {exc}")
        elif choice == "8":
            print("Goodbye.")
            return
        else:
            print("Please enter a number from 1 to 8.")
