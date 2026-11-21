import unittest
from unittest.mock import patch, Mock
from satou.core.model_inventory import InventoryError
from satou.core.resource_diagnostics import (
    memory_values, parse_gpus, nvidia_gpus, resident_snapshot,
    collect, snapshot, stats, summarize,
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
                      "0,GPU,100,N/A,100,0", "x,GPU,100,0,100,0", "x"*16385):
            self.assertIsNone(parse_gpus(value))

    def test_nvidia_unavailable(self):
        with patch("satou.core.resource_diagnostics.shutil.which", return_value=None):
            self.assertIsNone(nvidia_gpus())

    def test_nvidia_read_only_query(self):
        result = Mock(returncode=0, stdout="0,GPU,4096,1000,3000,4")
        with patch("satou.core.resource_diagnostics.shutil.which", return_value="nvidia-smi"), \
             patch("satou.core.resource_diagnostics.subprocess.run", return_value=result) as run:
            self.assertEqual(nvidia_gpus()[0]["used_mib"], 1000)
            self.assertFalse(run.call_args.kwargs["shell"])
            self.assertEqual(run.call_args.kwargs["timeout"], 5)
            self.assertIn("--format=csv,noheader,nounits", run.call_args.args[0])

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
