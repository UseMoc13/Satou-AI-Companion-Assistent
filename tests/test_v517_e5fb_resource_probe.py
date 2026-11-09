"""E5f-b read-only resource tracing; tests never contact Ollama/GPU."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from satou.core.model_residency import (
    ResidentModel, ResidencyError, ResidencySnapshot,
)
from satou.core.thermal_guard import GpuSnapshot
from scripts.e5fb_resource_probe import (
    ResourceReading, format_reading, main, read_ram_mib, sample_once,
)


def snapshot(count=1, size=1024):
    models = tuple(
        ResidentModel(f"qwen3.5:{i + 2}b", size, 2300) for i in range(count)
    )
    return ResidencySnapshot(models, sum(m.size_vram_mib for m in models))


class ProbeTests(unittest.TestCase):
    def test_default_dry_run_never_reads_sensors_or_provider(self):
        with patch("scripts.e5fb_resource_probe.ResidencyMonitor") as monitor, patch(
            "scripts.e5fb_resource_probe.read_gpu_snapshot"
        ) as gpu, patch(
            "scripts.e5fb_resource_probe.read_ram_mib"
        ) as ram, patch(
            "scripts.e5fb_resource_probe.time.sleep"
        ) as sleeper, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([]), 0)
        self.assertIn("DRY-RUN", out.getvalue())
        monitor.assert_not_called()
        gpu.assert_not_called()
        ram.assert_not_called()
        sleeper.assert_not_called()

    def test_custom_dry_run_flags_still_do_no_work(self):
        with patch("scripts.e5fb_resource_probe.ResidencyMonitor") as monitor, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--samples", "5", "--interval", "0.5"]), 0)
        self.assertIn("5 sampel", out.getvalue())
        monitor.assert_not_called()

    def test_reject_invalid_counts_and_nonfinite_interval_before_io(self):
        values = [
            ["--run", "--samples", "0"],
            ["--run", "--samples", "6"],
            ["--run", "--samples", "-1"],
            ["--run", "--interval", "0"],
            ["--run", "--interval", "nan"],
            ["--run", "--interval", "inf"],
            ["--run", "--interval", "5.1"],
        ]
        with patch("scripts.e5fb_resource_probe.ResidencyMonitor") as monitor, redirect_stdout(io.StringIO()):
            for args in values:
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    main(args)
        monitor.assert_not_called()

    def test_invalid_remote_endpoint_fails_before_sensor_access(self):
        settings = SimpleNamespace(ollama_url="https://example.com:443")
        with patch("satou.settings.Settings", return_value=settings), patch(
            "scripts.e5fb_resource_probe.read_gpu_snapshot"
        ) as gpu, patch(
            "scripts.e5fb_resource_probe.read_ram_mib"
        ) as ram, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--run"]), 2)
        self.assertIn("loopback", out.getvalue())
        self.assertNotIn("example.com", out.getvalue())
        gpu.assert_not_called()
        ram.assert_not_called()

    def test_run_two_bounded_snapshots_without_any_generation(self):
        monitor = Mock()
        monitor.snapshot.side_effect = [snapshot(1, 1400), snapshot(2, 1300)]
        settings = SimpleNamespace(ollama_url="http://127.0.0.1:11434")
        with patch("satou.settings.Settings", return_value=settings), patch(
            "scripts.e5fb_resource_probe.ResidencyMonitor", return_value=monitor
        ) as cls, patch(
            "scripts.e5fb_resource_probe.read_gpu_snapshot",
            return_value=GpuSnapshot(60, 3000, 34.2)
        ) as gpu, patch(
            "scripts.e5fb_resource_probe.read_ram_mib",
            return_value=(16000, 32000)
        ) as ram, patch(
            "scripts.e5fb_resource_probe.time.sleep"
        ) as sleeper, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--run", "--samples", "2", "--interval", "0.5"]), 0)
        cls.assert_called_once_with(settings.ollama_url)
        self.assertEqual(monitor.snapshot.call_count, 2)
        self.assertEqual(gpu.call_count, 2)
        self.assertEqual(ram.call_count, 2)
        sleeper.assert_called_once_with(0.5)
        text = out.getvalue()
        self.assertIn("1 model aktif", text)
        self.assertIn("2 model aktif", text)
        self.assertIn("SEMUA proses", text)
        self.assertNotIn("GPU idle", text)
        self.assertIn("tidak ada file", text)

    def test_unavailable_sensors_are_unknown_not_zero(self):
        resident = Mock()
        resident.snapshot.side_effect = ResidencyError("private details")
        reading = sample_once(1, resident, gpu_reader=lambda: None,
                              ram_reader=lambda: None)
        self.assertIsNone(reading.ollama_models)
        text = "\n".join(format_reading(reading))
        self.assertIn("sensor tidak tersedia", text)
        self.assertIn("Ollama tidak tersedia", text)
        self.assertNotIn("private details", text)

    def test_empty_ollama_snapshot_is_real_zero_not_unknown(self):
        resident = Mock()
        resident.snapshot.return_value = snapshot(0)
        r = sample_once(1, resident,
                        gpu_reader=lambda: None, ram_reader=lambda: None)
        self.assertEqual((r.ollama_models, r.ollama_model_vram_mib), (0, 0))
        self.assertIn("0 model aktif", "\n".join(format_reading(r)))

    def test_sensor_exception_not_reflected_in_output(self):
        def bad():
            raise RuntimeError("a private filesystem path")
        resident = Mock()
        resident.snapshot.return_value = snapshot(0)
        r = sample_once(2, resident, gpu_reader=bad, ram_reader=bad)
        s = "\n".join(format_reading(r))
        self.assertIn("sensor tidak tersedia", s)
        self.assertNotIn("filesystem", s)

    def test_ram_sensor_reads_existing_psutil_without_installing(self):
        fake = SimpleNamespace(
            virtual_memory=lambda: SimpleNamespace(
                total=32 * 1024 ** 3, available=16 * 1024 ** 3
            )
        )
        with patch.dict("sys.modules", {"psutil": fake}):
            self.assertEqual(read_ram_mib(), (16384, 32768))

    def test_ram_sensor_rejects_impossible_negative_available(self):
        fake = SimpleNamespace(virtual_memory=lambda:
            SimpleNamespace(total=10000, available=-1))
        with patch.dict("sys.modules", {"psutil": fake}):
            self.assertIsNone(read_ram_mib())

    def test_explicit_run_one_sample_never_sleeps(self):
        settings = SimpleNamespace(ollama_url="http://localhost:11434")
        monitor = Mock()
        monitor.snapshot.return_value = snapshot(1)
        with patch("satou.settings.Settings", return_value=settings), patch(
            "scripts.e5fb_resource_probe.ResidencyMonitor",
            return_value=monitor
        ), patch(
            "scripts.e5fb_resource_probe.read_gpu_snapshot",
            return_value=None
        ), patch(
            "scripts.e5fb_resource_probe.read_ram_mib",
            return_value=None
        ), patch("scripts.e5fb_resource_probe.time.sleep") as sleeper, redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--run", "--samples", "1"]), 0)
        sleeper.assert_not_called()
        monitor.snapshot.assert_called_once_with()

    def test_bad_sample_identifier_fails_without_probe(self):
        monitor = Mock()
        with self.assertRaises(ValueError):
            sample_once(True, monitor)
        monitor.snapshot.assert_not_called()


if __name__ == "__main__":
    unittest.main()
