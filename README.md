# IT Diagnostic Toolkit

A beginner-friendly, read-only command-line toolkit for collecting useful first-line IT support diagnostics. It gathers basic computer details, checks a single HTTPS endpoint, resolves a short list of domains, inspects local network information, and can ping one validated host at a time. It can save the results as readable TXT and structured JSON reports.

The project is designed as a practical portfolio example for IT Support, Help Desk, Junior Network Technician, and Technical Support roles. It uses Python's standard library and does not require administrator privileges.

## Features

- **System information:** OS name and version, architecture, Python version, and processor information when available.
- **Internet connectivity:** one HTTPS `HEAD` request to `example.com`, with response latency on success and attempt duration on failure.
- **DNS diagnostics:** resolve `example.com`, `github.com`, and `python.org`, or call the resolver module with another validated domain.
- **Network diagnostics:** best-effort local IPv4 address and default gateway, plus a one-host ping option. Ping round-trip latency is extracted when the system output format supports it; the overall check duration is reported separately.
- **Diagnostic reports:** timestamped TXT and JSON output, with a reminder to review technical details before sharing.
- **Menu-driven CLI:** numbered choices, individual checks, run-all, report saving, and clear beginner-oriented prompts.
- **Safety:** no network scanning, shell command composition, system configuration changes, or elevated permissions.

## Requirements

- Python 3.10 or newer (tested with Python 3.12).
- Windows, macOS, or Linux. Windows is supported; some local network details depend on OS tools and routing state.
- No third-party Python packages.

## Installation

Clone or download this project, then open a terminal in the project folder:

```powershell
cd it-diagnostic-toolkit
```

There are no dependencies to install. `requirements.txt` is intentionally unnecessary because the project uses only Python's standard library.

## How to run

From the project folder:

```powershell
python -m it_diagnostic_toolkit
```

On systems where the Python launcher is preferred, use:

```powershell
py -3 -m it_diagnostic_toolkit
```

Choose a numbered option from the menu. Option 6 runs the standard diagnostics. Option 7 saves both report formats into a `reports` subfolder in the current working directory. That folder is ignored by Git.

## Usage examples

Interactive session:

```text
Choose an option:
  1. System information
  2. Internet connectivity
  3. DNS diagnostics (example.com, github.com, python.org)
  4. Local network information
  5. Ping one IP address or hostname
  6. Run all diagnostics
  7. Save TXT and JSON reports
  8. Exit
Enter 1-8: 6
```

Use option 5 to test one target such as `192.0.2.10` or `router.example.net`. The input is validated and sent to the system ping utility as a single host argument; the toolkit sends one ping only.

For Python integrations, the diagnostic functions are importable:

```python
from it_diagnostic_toolkit.network import resolve_domain, ping_host

print(resolve_domain("example.com"))
print(ping_host("192.0.2.10"))
```

## Project structure

```text
it-diagnostic-toolkit/
├── it_diagnostic_toolkit/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py
│   ├── network.py
│   ├── reports.py
│   └── system_info.py
├── tests/
│   └── test_toolkit.py
├── .gitignore
├── LICENSE
└── README.md
```

## Testing

Run the automated test suite from the project folder:

```powershell
python -m unittest discover -s tests -v
```

Network operations are mocked in tests where appropriate, so the suite does not require internet access.

## Limitations

- An HTTPS request to one public endpoint is a useful basic check, not a complete diagnosis of every network path, proxy, firewall, or captive portal.
- DNS results depend on the computer's configured resolver and current network.
- Local IP and gateway details are best-effort. Windows gateway lookup reads the IPv4 route table and selects the lowest-metric default route; Linux reads `/proc/net/route`. macOS gateway lookup is not implemented yet.
- Ping may be unavailable or blocked by a firewall or remote host. A failed ping does not prove the host is offline.
- Ping latency parsing recognizes common English output formats. Localized system output may leave round-trip latency unavailable, while still reporting whether the ping command succeeded and how long the check took.
- Processor details may be blank or generic on some systems.
- Reports can reveal host and network information. Review the TXT and JSON files before sharing them.

## Future improvements

- Add optional IPv6 route and gateway reporting.
- Add macOS default-gateway reporting.
- Add a user-configurable list of DNS and HTTPS test targets.
- Include a guided troubleshooting checklist and remediation notes.
- Add structured logging and platform-specific diagnostics with additional tests.

## License

Released under the MIT License. See [LICENSE](LICENSE).
