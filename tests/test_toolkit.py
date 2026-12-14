"""Unit tests for the IT Diagnostic Toolkit."""

from __future__ import annotations

import json
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from it_diagnostic_toolkit import cli, network, reports, system_info


class SystemInfoTests(unittest.TestCase):
    def test_collect_system_info_has_expected_fields(self) -> None:
        info = system_info.collect_system_info()
        self.assertEqual(set(info), {"operating_system", "operating_system_version", "architecture", "python_version", "processor"})
        self.assertTrue(info["python_version"])


class HostValidationTests(unittest.TestCase):
    def test_accepts_hostname_and_ip(self) -> None:
        self.assertEqual(network.validate_host_or_ip("example.com"), "example.com")
        self.assertEqual(network.validate_host_or_ip("router"), "router")
        self.assertEqual(network.validate_host_or_ip("127.0.0.1"), "127.0.0.1")
        self.assertEqual(network.validate_host_or_ip("2001:db8::1"), "2001:db8::1")

    def test_rejects_command_options_and_malformed_names(self) -> None:
        for value in ("", "-n", "hello world", "bad..name", "http://example.com"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                network.validate_host_or_ip(value)

    @patch("it_diagnostic_toolkit.network.socket.getaddrinfo")
    def test_dns_rejects_invalid_host_without_lookup(self, getaddrinfo: MagicMock) -> None:
        result = network.resolve_domain("https://example.com/path")
        self.assertFalse(result["resolved"])
        getaddrinfo.assert_not_called()

    @patch("it_diagnostic_toolkit.network.subprocess.run")
    def test_ping_invalid_input_never_runs_command(self, run: MagicMock) -> None:
        outcome = network.ping_host("example.com; shutdown")
        self.assertFalse(outcome["reachable"])
        run.assert_not_called()


class NetworkTests(unittest.TestCase):
    @patch("it_diagnostic_toolkit.network.socket.getaddrinfo", return_value=[(socket.AF_INET, 1, 6, "", ("192.0.2.4", 0)), (socket.AF_INET, 1, 6, "", ("192.0.2.4", 0))])
    def test_dns_deduplicates_addresses(self, getaddrinfo: MagicMock) -> None:
        result = network.resolve_domain("example.com")
        self.assertTrue(result["resolved"])
        self.assertEqual(result["addresses"], ["192.0.2.4"])

    @patch("it_diagnostic_toolkit.network.socket.getaddrinfo", side_effect=socket.gaierror("name not known"))
    def test_dns_failure_is_reported(self, getaddrinfo: MagicMock) -> None:
        result = network.resolve_domain("example.com")
        self.assertFalse(result["resolved"])
        self.assertIn("DNS lookup failed", result["message"])

    @patch("it_diagnostic_toolkit.network.urllib.request.urlopen", side_effect=OSError("offline"))
    def test_internet_failure_is_reported(self, urlopen: MagicMock) -> None:
        result = network.test_internet_connectivity()
        self.assertFalse(result["connected"])
        self.assertIsNone(result["response_time_ms"])
        self.assertIsInstance(result["check_duration_ms"], float)
        self.assertIn("Connection failed", result["message"])

    @patch("it_diagnostic_toolkit.network.subprocess.run")
    @patch("it_diagnostic_toolkit.network.platform.system", return_value="Windows")
    def test_ping_uses_one_bounded_packet_and_argument_list(self, system: MagicMock, run: MagicMock) -> None:
        run.return_value.returncode = 0
        run.return_value.stdout = "Reply from 192.0.2.4: time=24ms"
        run.return_value.stderr = ""
        result = network.ping_host("example.com")
        self.assertTrue(result["reachable"])
        self.assertEqual(result["response_time_ms"], 24.0)
        self.assertIsNotNone(result["check_duration_ms"])
        args, kwargs = run.call_args
        self.assertEqual(args[0][:4], ["ping", "-n", "1", "-w"])
        self.assertEqual(args[0][-1], "example.com")
        self.assertFalse(kwargs["shell"])

    @patch("it_diagnostic_toolkit.network.subprocess.run")
    def test_ping_rejects_non_positive_or_non_finite_timeout(self, run: MagicMock) -> None:
        for timeout in (0, -1, float("nan"), float("inf")):
            with self.subTest(timeout=timeout):
                outcome = network.ping_host("router", timeout=timeout)
                self.assertFalse(outcome["reachable"])
                self.assertIn("finite, positive timeout", outcome["message"])
        run.assert_not_called()

    @patch("it_diagnostic_toolkit.network.urllib.request.urlopen")
    def test_internet_check_rejects_invalid_timeout_without_request(self, urlopen: MagicMock) -> None:
        result = network.test_internet_connectivity(timeout=float("inf"))
        self.assertFalse(result["connected"])
        self.assertIsNone(result["response_time_ms"])
        urlopen.assert_not_called()

    @patch("it_diagnostic_toolkit.network.urllib.request.urlopen")
    def test_internet_success_includes_http_status_and_elapsed_time(self, urlopen: MagicMock) -> None:
        response = MagicMock()
        response.status = 204
        response.__enter__.return_value = response
        urlopen.return_value = response
        result = network.test_internet_connectivity()
        self.assertTrue(result["connected"])
        self.assertEqual(result["http_status"], 204)
        self.assertIsInstance(result["response_time_ms"], float)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_method(), "HEAD")

    @patch("it_diagnostic_toolkit.network.subprocess.run", side_effect=subprocess.TimeoutExpired("ping", 1))
    @patch("it_diagnostic_toolkit.network.platform.system", return_value="Windows")
    def test_ping_timeout_is_reported_without_crashing(self, system: MagicMock, run: MagicMock) -> None:
        result = network.ping_host("example.com")
        self.assertFalse(result["reachable"])
        self.assertIn("timed out", result["message"])
        self.assertIsNone(result["response_time_ms"])

    @patch("it_diagnostic_toolkit.network.subprocess.run")
    @patch("it_diagnostic_toolkit.network.platform.system", return_value="Darwin")
    def test_macos_ping_uses_millisecond_timeout(self, system: MagicMock, run: MagicMock) -> None:
        run.return_value.returncode = 0
        run.return_value.stdout = "64 bytes from 192.0.2.4: time=2.4 ms"
        run.return_value.stderr = ""
        network.ping_host("example.com", timeout=3)
        self.assertEqual(run.call_args.args[0], ["ping", "-c", "1", "-W", "3000", "example.com"])

    @patch("it_diagnostic_toolkit.network.subprocess.run")
    def test_windows_gateway_skips_unspecified_route(self, run: MagicMock) -> None:
        run.return_value.returncode = 0
        run.return_value.stdout = (
            "IPv4 Route Table\n"
            "Network Destination        Netmask          Gateway       Interface  Metric\n"
            "          0.0.0.0          0.0.0.0          0.0.0.0     192.0.2.10     25\n"
            "          0.0.0.0          0.0.0.0     192.0.2.2     192.0.2.10     40\n"
            "          0.0.0.0          0.0.0.0     192.0.2.1     192.0.2.10     25\n"
        )
        self.assertEqual(network._windows_default_gateway(), "192.0.2.1")
        self.assertEqual(run.call_args.args[0], ["route", "print", "-4"])
        self.assertFalse(run.call_args.kwargs["shell"])

    @patch("it_diagnostic_toolkit.network.socket.socket", side_effect=OSError("socket unavailable"))
    def test_local_ip_failure_is_reported_as_unavailable(self, socket_factory: MagicMock) -> None:
        self.assertIsNone(network._local_ip())


class ReportTests(unittest.TestCase):
    def test_report_is_timestamped_and_saved_as_txt_and_json(self) -> None:
        report = reports.make_report({"network_information": {"local_ip": "192.0.2.5"}})
        self.assertTrue(report["generated_at"])
        with tempfile.TemporaryDirectory() as temp_dir:
            txt_path, json_path = reports.save_reports(report, Path(temp_dir))
            self.assertTrue(txt_path.exists())
            self.assertTrue(json_path.exists())
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8")), report)
            txt_content = txt_path.read_text(encoding="utf-8")
            json_content = json_path.read_text(encoding="utf-8")
            self.assertIn("review", txt_content.lower())
            self.assertIn("Local IP", reports.format_text_report(report))
            self.assertIn("technical information", json_content)
            self.assertIn("Generated:", txt_content)


class RunAllTests(unittest.TestCase):
    @patch("it_diagnostic_toolkit.cli.resolve_domain", return_value={"resolved": True})
    @patch("it_diagnostic_toolkit.cli.collect_network_info", side_effect=OSError("route table unavailable"))
    @patch("it_diagnostic_toolkit.cli.test_internet_connectivity", return_value={"connected": False})
    @patch("it_diagnostic_toolkit.cli.collect_system_info", return_value={"operating_system": "Windows"})
    def test_run_all_keeps_other_results_when_one_check_raises(
        self, system_info_mock: MagicMock, internet_mock: MagicMock,
        network_mock: MagicMock, dns_mock: MagicMock,
    ) -> None:
        results = cli.run_all_diagnostics()
        self.assertEqual(results["system_information"]["operating_system"], "Windows")
        self.assertFalse(results["internet_connectivity"]["connected"])
        self.assertIn("error", results["network_information"])
        self.assertEqual(set(results["dns_diagnostics"]), set(network.COMMON_DOMAINS))


if __name__ == "__main__":
    unittest.main()


if __name__ == "__main__":
    unittest.main()
