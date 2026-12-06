import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from satou.voice import audio_bank_manager as bank


class AudioBankRecentOrderTests(unittest.TestCase):
    def test_newest_files_are_returned_first_with_timestamp(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ace = root / "ace-v1"
            ace.mkdir()
            older = ace / ("a" * 64 + ".wav")
            # CIAE action WAVs live directly in the shared Capri action-cache root.
            newer = root / ("b" * 64 + ".wav")
            older.write_bytes(b"wav")
            newer.write_bytes(b"wav")
            import os
            os.utime(older, (100, 100))
            os.utime(newer, (200, 200))
            settings = object()
            with patch.object(bank, "current_entries", return_value={} ), \
                 patch.object(bank, "wav_duration", return_value=500):
                result = bank.list_entries(settings, 0, root)
            self.assertEqual([row["id"] for row in result["entries"]],
                             ["ciae:" + "b" * 64, "ace:" + "a" * 64])
            self.assertEqual(result["entries"][0]["modified_ms"], 200000)
            self.assertEqual(result["sort"], "recent")

    def test_pagination_uses_same_recent_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ace = root / "ace-v1"
            ace.mkdir()
            for index in range(3):
                path = ace / (f"{index + 1:064x}" + ".wav")
                path.write_bytes(b"wav")
                import os
                os.utime(path, (100 + index, 100 + index))
            with patch.object(bank, "current_entries", return_value={}), \
                 patch.object(bank, "wav_duration", return_value=250):
                first = bank.list_entries(object(), 0, root)
                second = bank.list_entries(object(), 1, root)
            self.assertEqual(first["entries"][0]["id"], "ace:" + f"{3:064x}")
            self.assertEqual(second["entries"][0]["id"], "ace:" + f"{2:064x}")


if __name__ == "__main__":
    unittest.main()
