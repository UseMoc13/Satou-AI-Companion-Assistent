import unittest
import subprocess
from unittest.mock import patch, Mock
from satou.core.model_inventory import InventoryError
from satou.core.resource_diagnostics import (
    memory_values, parse_gpus, nvidia_gpus, resident_snapshot,
    collect, snapshot, stats, summarize, find_nvidia_smi, nvidia_probe,
    query_nvidia, execution_error_status,
)


class ResourceDiagnosticsTests(unittest.TestCase):
    def test_memory_valid(self):
        self.assertEqual(memory_values(100, 30),
                         {"total_bytes": 100, "available_bytes": 30, "used_bytes": 70})

    def test_memory_invalid(self):
        for total, free in [(0, 0), (100, 101), (100, -1), (True, 0), (100, "30")]:
            self.assertIsNone(memory_values(total, free))

    def test_nvidia_multiple_devices(self):
        result = parse_gpus("0, NVIDIA GeForce RTX 3050, 4096, 2000, 1900, 5\n"
                            "1, NVIDIA GeForce RTX 3060, 6144, 3000, 3000, N/A\n")
        self.assertEqual(result[0]["free_mib"], 1900)
        self.assertIsNone(result[1]["utilization_percent"])

    def test_nvidia_bad_data_unknown(self):
        for value in ("", "0,GPU,100,90,90,0", "0,GPU,100,0,100,0\n0,GPU,100,0,100,0",
                      "0,GPU,100,garbage,100,0", "x,GPU,100,0,100,0", "x"*16385):
            self.assertIsNone(parse_gpus(value))

    def test_nvidia_unavailable(self):
        with patch("satou.core.resource_diagnostics.find_nvidia_smi", return_value=None):
            self.assertIsNone(nvidia_gpus())

    def test_nvidia_read_only_query(self):
        result = Mock(returncode=0, stdout="0,GPU,4096,1000,3000,4")
        with patch("satou.core.resource_diagnostics.find_nvidia_smi", return_value="nvidia-smi"), \
             patch("satou.core.resource_diagnostics.subprocess.run", return_value=result) as run:
            self.assertEqual(nvidia_gpus()[0]["used_mib"], 1000)
            self.assertFalse(run.call_args.kwargs["shell"])
            self.assertEqual(run.call_args.kwargs["timeout"], 5)
            self.assertIn("--format=csv,noheader,nounits", run.call_args.args[0])
            self.assertEqual(run.call_args.kwargs["executable"], "nvidia-smi")
            self.assertEqual(run.call_args.kwargs["stdin"], subprocess.DEVNULL)

    def test_partial_memory_fields_remain_unknown(self):
        result = parse_gpus("0,GPU,4096,[N/A],1800,N/A")
        self.assertEqual(result[0]["free_mib"], 1800)
        self.assertIsNone(result[0]["used_mib"])
        self.assertIsNone(result[0]["utilization_percent"])

    def test_memory_only_csv(self):
        result = parse_gpus("0,GPU,4096,1000,3000", memory_only=True)
        self.assertEqual(result[0]["free_mib"], 3000)
        self.assertIsNone(result[0]["utilization_percent"])

    def test_windows_standard_path_fallback(self):
        with patch("satou.core.resource_diagnostics.shutil.which", return_value=None), \
             patch("satou.core.resource_diagnostics.os.name", "nt"), \
             patch("satou.core.resource_diagnostics.os.path.isabs", return_value=True), \
             patch("satou.core.resource_diagnostics.ctypes.sizeof", return_value=8), \
             patch("satou.core.resource_diagnostics.os.path.isfile", side_effect=[False, True]):
            self.assertTrue(find_nvidia_smi().endswith("nvidia-smi.exe"))

    def test_probe_fallback(self):
        outputs = [Mock(returncode=1), Mock(returncode=0, stdout="0,GPU,4096,1200,2800")]
        with patch("satou.core.resource_diagnostics.find_nvidia_smi", return_value="nvidia-smi"), \
             patch("satou.core.resource_diagnostics.subprocess.run", side_effect=outputs) as run:
            data, status = nvidia_probe()
            self.assertEqual(status, "memory_only")
            self.assertEqual(data[0]["free_mib"], 2800)
            self.assertNotIn("utilization.gpu", run.call_args.args[0][1])

    def test_probe_timeout_no_retry(self):
        with patch("satou.core.resource_diagnostics.find_nvidia_smi", return_value="nvidia-smi"), \
             patch("satou.core.resource_diagnostics.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("nvidia-smi", 5)) as run:
            self.assertEqual(nvidia_probe(), (None, "timeout"))
            self.assertEqual(run.call_count, 1)

    def test_probe_missing_executable(self):
        with patch("satou.core.resource_diagnostics.find_nvidia_smi", return_value=None):
            self.assertEqual(nvidia_probe(), (None, "executable_not_found"))

    def test_probe_does_not_print_raw_error(self):
        with patch("satou.core.resource_diagnostics.find_nvidia_smi", return_value="nvidia-smi"), \
             patch("satou.core.resource_diagnostics.subprocess.run",
                   return_value=Mock(returncode=1, stderr="private path")):
            self.assertEqual(nvidia_probe(), (None, "query_failed"))

    def test_real_laptop_csv_baseline(self):
        data = parse_gpus("0, NVIDIA GeForce RTX 3050 Laptop GPU, 4096, 2, 3961, 0")
        self.assertEqual((data[0]["total_mib"], data[0]["used_mib"], data[0]["free_mib"]),
                         (4096, 2, 3961))

    def test_windows_hidden_flag_retry(self):
        outputs = [OSError(22, "private path"),
                   Mock(returncode=0, stdout="0,GPU,4096,2,3961,0")]
        with patch("satou.core.resource_diagnostics.os.name", "nt"), \
             patch("satou.core.resource_diagnostics.subprocess.CREATE_NO_WINDOW", 0x08000000, create=True), \
             patch("satou.core.resource_diagnostics.subprocess.run", side_effect=outputs) as run:
            data, status = query_nvidia("nvidia-smi.exe")
            self.assertEqual(status, "ok")
            self.assertEqual(data[0]["free_mib"], 3961)
            self.assertEqual([c.kwargs["creationflags"] for c in run.call_args_list], [0x08000000, 0])
            self.assertTrue(all(c.kwargs["stdin"] == subprocess.DEVNULL for c in run.call_args_list))

    def test_windows_error_code_no_raw_path(self):
        exc = OSError(13, "private filename")
        exc.winerror = 5
        self.assertEqual(execution_error_status(exc), "execution_failed:winerror=5")
        self.assertEqual(execution_error_status(OSError(2, "private path")), "execution_failed:errno=2")
        self.assertEqual(execution_error_status(OSError("private path")), "execution_failed")

    def test_final_execution_error_returned(self):
        exc = OSError(13, "private filename")
        exc.winerror = 6
        with patch("satou.core.resource_diagnostics.os.name", "nt"), \
             patch("satou.core.resource_diagnostics.subprocess.CREATE_NO_WINDOW", 0x08000000, create=True), \
             patch("satou.core.resource_diagnostics.subprocess.run", side_effect=exc) as run:
            self.assertEqual(query_nvidia("nvidia-smi.exe"), (None, "execution_failed:winerror=6"))
            self.assertEqual(run.call_count, 2)

    def test_windows_native_path_preferred(self):
        with patch("satou.core.resource_diagnostics.os.name", "nt"), \
             patch("satou.core.resource_diagnostics.os.path.isabs", return_value=True), \
             patch("satou.core.resource_diagnostics.ctypes.sizeof", return_value=8), \
             patch("satou.core.resource_diagnostics.os.path.isfile", return_value=True), \
             patch("satou.core.resource_diagnostics.shutil.which") as which:
            self.assertIn("System32", find_nvidia_smi())
            which.assert_not_called()

    def test_resident_deduplicates(self):
        c = Mock()
        c.request.return_value = {"models": [{"name": "a", "size": 100, "size_vram": 60},
                                             {"name": "a:latest", "size": 100, "size_vram": 60}]}
        result = resident_snapshot(c)
        self.assertEqual(result["loaded_bytes"], 100)
        self.assertEqual(result["reported_vram_bytes"], 60)
        c.request.assert_called_once_with("/api/ps")

    def test_resident_empty_distinct_from_unknown(self):
        c = Mock()
        c.request.return_value = {"models": []}
        self.assertEqual(resident_snapshot(c)["reported_vram_bytes"], 0)
        c.request.side_effect = InventoryError("offline")
        self.assertIsNone(resident_snapshot(c))

    def test_missing_residency_field_not_zero(self):
        c = Mock()
        c.request.return_value = {"models": [{"name": "a", "size": 20}]}
        self.assertIsNone(resident_snapshot(c)["reported_vram_bytes"])

    def test_independent_probes(self):
        result = snapshot(None, ram_probe=lambda: memory_values(100, 50), gpu_probe=lambda: None)
        self.assertEqual(result["ram"]["available_bytes"], 50)
        self.assertIsNone(result["nvidia"])
        self.assertIsNone(result["ollama"])

    def test_bounded_sampling(self):
        probe = Mock(return_value={})
        sleeper = Mock()
        self.assertEqual(len(collect(None, 3, 2, sample=probe, sleeper=sleeper)), 3)
        self.assertEqual(sleeper.call_count, 2)
        for count, interval in ((0, 1), (31, 1), (30, 10), (1, 0), (True, 1)):
            with self.assertRaises(ValueError):
                collect(None, count, interval, sample=probe, sleeper=sleeper)

    def test_stats_keep_unknown(self):
        self.assertEqual(stats([None, 10, 20])["median"], 15)
        self.assertEqual(stats([None, 10, 20])["valid_samples"], 2)
        self.assertIsNone(stats([None])["min"])
        self.assertEqual(stats([0])["median"], 0)

    def test_summary_gpu_missing_sample(self):
        a = {"ram": memory_values(100, 40), "nvidia": parse_gpus("0,GPU,100,40,50,4"),
             "ollama": {"reported_vram_bytes": 30}}
        b = {"ram": None, "nvidia": None, "ollama": None}
        result = summarize([a, b])
        self.assertEqual(result["nvidia"][0]["free_mib"]["valid_samples"], 1)
        self.assertEqual(result["nvidia"][0]["free_mib"]["min"], 50)
        self.assertEqual(result["ollama_reported_vram_bytes"]["median"], 30)


if __name__ == "__main__":
    unittest.main()
