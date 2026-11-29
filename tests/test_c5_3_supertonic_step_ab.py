"""C5.3 opt-in local Supertonic step A/B guards, no ONNX/audio device.

Worker synthesis, settings, and WAVs are synthetic. No cloud, mic, Groq,
personal text, gesture, camera, desktop or network is accessed.
"""
from __future__ import annotations

import io
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import wave

from satou.voice.supertonic_step_experiment_c53 import select_supertonic_steps
from satou.voice.supertonic_backend import _Worker
from satou.voice import supertonic_ab_experiment_c53 as ab


class FakeWorker:
    def __init__(self):
        self.calls = []
        self.ready = False
        self.closed = False
        self.fail_ready = False
        self.fail_synthesis = False

    def _start(self, settings, cancel, timeout):
        if self.fail_ready:
            raise RuntimeError("synthetic worker unavailable")
        self.ready = True

    def synthesize(self, text, lang, output, settings, cancel):
        if self.fail_synthesis:
            return False
        assert self.ready
        assert not cancel.is_set()
        steps = select_supertonic_steps(settings)
        self.calls.append((steps, lang, text, settings.supertonic_voice))
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(output), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(24000)
            wav.writeframes(b"\x00\x10" * 2400)
        return True

    def close(self):
        self.closed = True


def cfg(character="capri", steps=8, experiment="off"):
    return SimpleNamespace(
        character_id=character, supertonic_steps=steps,
        capri_supertonic_step_experiment=experiment,
        supertonic_voice="F1", supertonic_timeout=90, profile=False)


class CapriStepExperimentTests(unittest.TestCase):
    def test_missing_option_keeps_current_baseline(self):
        self.assertEqual(select_supertonic_steps(
            SimpleNamespace(supertonic_steps=8, character_id="capri")), 8)

    def test_explicit_off_keeps_baseline_8(self):
        self.assertEqual(select_supertonic_steps(cfg()), 8)

    def test_7_is_explicit_capri_only(self):
        self.assertEqual(select_supertonic_steps(cfg(experiment="7")), 7)

    def test_6_is_explicit_capri_only(self):
        self.assertEqual(select_supertonic_steps(cfg(experiment="6")), 6)

    def test_satou_never_inherits_capri_experiment(self):
        for value in ("off", "7", "6", "untrusted"):
            with self.subTest(mode=value):
                self.assertEqual(select_supertonic_steps(
                    cfg(character="satou", experiment=value)), 8)

    def test_custom_baseline_respected_when_experiment_off(self):
        self.assertEqual(select_supertonic_steps(
            cfg(steps=11, experiment="off")), 11)

    def test_custom_baseline_cannot_be_silently_overridden(self):
        with self.assertRaisesRegex(ValueError, "baseline steps=8"):
            select_supertonic_steps(cfg(steps=11, experiment="7"))

    def test_bad_capri_modes_rejected(self):
        for value in ("auto", "true", "8", 7, True, None, ""):
            with self.subTest(mode=value):
                with self.assertRaises(ValueError):
                    select_supertonic_steps(cfg(experiment=value))

    def test_bad_baseline_types_and_range_rejected(self):
        for value in (True, 1, 17, 8.0, None, -1):
            with self.subTest(steps=value):
                with self.assertRaises(ValueError):
                    select_supertonic_steps(cfg(steps=value))

    def test_worker_ipc_default_and_optin_use_same_voice(self):
        for character, mode, expected in [
            ("capri", "off", 8),
            ("capri", "7", 7),
            ("capri", "6", 6),
            ("satou", "7", 8),
        ]:
            with self.subTest(character=character, mode=mode):
                worker = _Worker()
                stream = io.StringIO()
                worker._proc = SimpleNamespace(stdin=stream)
                with patch.object(worker, "_start"), \
                     patch.object(worker, "_await", return_value={"ok": True}):
                    status = worker.synthesize(
                        "synthetic private-like example", "id", Path("fake.wav"),
                        cfg(character=character, experiment=mode),
                        threading.Event())
                self.assertTrue(status)
                data = json.loads(stream.getvalue().strip())
                self.assertEqual(data["steps"], expected)
                self.assertEqual(data["speed"], 1.05)
                self.assertEqual(data["lang"], "id")

    def test_profile_never_logs_speech_text(self):
        worker = _Worker()
        worker._proc = SimpleNamespace(stdin=io.StringIO())
        settings = cfg(experiment="7")
        settings.profile = True
        out = io.StringIO()
        with patch.object(worker, "_start"), \
             patch.object(worker, "_await", return_value={"ok": True}), \
             redirect_stdout(out):
            worker.synthesize("never-log-my-text-here", "id", Path("fake.wav"),
                              settings, threading.Event())
        self.assertIn("inference steps: 7", out.getvalue())
        self.assertNotIn("never-log-my-text-here", out.getvalue())

    def run_trial(self, folder, *, candidate=7, repeats=3, run_id="QA_1",
                  preset=None, worker=None):
        worker = worker or FakeWorker()
        settings = cfg()
        with patch.object(ab, "ROOT", Path(folder)), \
             patch.object(ab, "preset_for", return_value=preset):
            report = ab.run_ab(settings, run_id, candidate=candidate,
                               repeats=repeats, worker_factory=lambda: worker)
        return worker, report

    def test_generator_alternates_trials_and_retains_two_wavs(self):
        with tempfile.TemporaryDirectory() as base:
            worker, report = self.run_trial(base)
            self.assertEqual(
                [row[0] for row in worker.calls], [8, 7, 7, 8, 8, 7])
            self.assertTrue(worker.ready and worker.closed)
            self.assertEqual(report["repetitions_per_variant"], 3)
            self.assertFalse(report["quality_verified"])
            self.assertFalse(report["production_setting_changed"])
            self.assertEqual(len(report["synthesis_ms"]["baseline_samples"]), 3)
            self.assertEqual(len(report["synthesis_ms"]["candidate_samples"]), 3)
            target = Path(base) / "benchmarks" / "c5-3-local" / "QA_1"
            self.assertEqual(sorted(p.name for p in target.iterdir()),
                             ["baseline-8.wav", "candidate-7.wav"])
            self.assertEqual(report["wav"]["baseline"]["sample_rate_hz"], 24000)

    def test_candidate_6_uses_two_fixed_step_counts(self):
        with tempfile.TemporaryDirectory() as base:
            worker, report = self.run_trial(
                base, candidate=6, repeats=2)
            self.assertEqual([row[0] for row in worker.calls], [8, 6, 6, 8])
            self.assertEqual(report["candidate_steps"], 6)
            self.assertEqual(report["saved_wav_names"],
                             ["baseline-8.wav", "candidate-6.wav"])

    def test_original_owner_settings_not_mutated(self):
        with tempfile.TemporaryDirectory() as base:
            source = cfg(experiment="off")
            worker = FakeWorker()
            with patch.object(ab, "ROOT", Path(base)), \
                 patch.object(ab, "preset_for", return_value=None):
                ab.run_ab(source, "stable", worker_factory=lambda: worker)
            self.assertEqual(source.supertonic_steps, 8)
            self.assertEqual(source.capri_supertonic_step_experiment, "off")
            self.assertEqual(source.character_id, "capri")

    def test_saved_voice_identity_used_for_both_variants(self):
        preset = SimpleNamespace(
            supertonic_voice="F4", kokoro_speaker=-1)
        with tempfile.TemporaryDirectory() as base:
            worker, _ = self.run_trial(base, preset=preset)
            self.assertEqual({item[3] for item in worker.calls}, {"F4"})

    def test_duplicate_run_refuses_without_overwrite_or_worker_start(self):
        with tempfile.TemporaryDirectory() as base:
            self.run_trial(base)
            target = Path(base) / "benchmarks" / "c5-3-local" / "QA_1"
            wav = target / "baseline-8.wav"
            contents = wav.read_bytes()
            worker = FakeWorker()
            with patch.object(ab, "ROOT", Path(base)):
                with self.assertRaisesRegex(ValueError, "already exists"):
                    ab.run_ab(cfg(), "QA_1", worker_factory=lambda: worker)
            self.assertEqual(wav.read_bytes(), contents)
            self.assertFalse(worker.ready)

    def test_invalid_ids_are_rejected_before_creating_files(self):
        for run_id in ("../secret", ".", " spaced ", "?", "", "x" * 33):
            with self.subTest(run_id=run_id), tempfile.TemporaryDirectory() as base:
                with patch.object(ab, "ROOT", Path(base)):
                    with self.assertRaisesRegex(ValueError, "invalid run id"):
                        ab.run_ab(cfg(), run_id)
                self.assertFalse((Path(base) / "benchmarks").exists())

    def test_invalid_trial_parameters_do_not_create_files(self):
        for candidate, repeats in [(5, 3), (8, 3), (7, 1), (7, 7),
                                   (True, 3), (7, True)]:
            with self.subTest(params=(candidate, repeats)), \
                 tempfile.TemporaryDirectory() as base:
                with patch.object(ab, "ROOT", Path(base)):
                    with self.assertRaises(ValueError):
                        ab.run_ab(cfg(), "Run", candidate=candidate,
                                  repeats=repeats)
                self.assertFalse((Path(base) / "benchmarks").exists())

    def test_worker_preload_error_closes_and_creates_no_wavs(self):
        with tempfile.TemporaryDirectory() as base:
            worker = FakeWorker()
            worker.fail_ready = True
            with patch.object(ab, "ROOT", Path(base)), \
                 patch.object(ab, "preset_for", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "synthetic worker"):
                    ab.run_ab(cfg(), "fail", worker_factory=lambda: worker)
            self.assertTrue(worker.closed)
            self.assertFalse((Path(base) / "benchmarks").exists())

    def test_failed_synthesis_closes_worker_without_claiming_success(self):
        with tempfile.TemporaryDirectory() as base:
            worker = FakeWorker()
            worker.fail_synthesis = True
            with patch.object(ab, "ROOT", Path(base)), \
                 patch.object(ab, "preset_for", return_value=None):
                with self.assertRaisesRegex(RuntimeError, "synthesis failed"):
                    ab.run_ab(cfg(), "fail", worker_factory=lambda: worker)
            self.assertTrue(worker.closed)

    def test_cli_is_explicit_and_never_echoes_owner_path_or_phrase(self):
        with patch.object(ab, "run_ab", return_value={
            "schema": "c5_3", "candidate_steps": 7, "quality_verified": False
        }) as run:
            text = io.StringIO()
            with redirect_stdout(text):
                status = ab.main(["--run-id", "test_1", "--candidate", "7"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(text.getvalue())["candidate_steps"], 7)
        self.assertNotIn("Senang bisa mengobrol", text.getvalue())
        self.assertFalse(json.loads(text.getvalue())["quality_verified"])
        self.assertEqual(run.call_args.kwargs["candidate"], 7)

    def test_cli_invalid_run_id_reports_static_failure(self):
        error = io.StringIO()
        with redirect_stderr(error):
            status = ab.main(["--run-id", "../my-personal-files",
                              "--candidate", "7"])
        self.assertEqual(status, 2)
        self.assertNotIn("my-personal-files", error.getvalue())
        self.assertIn("produksi tidak diubah", error.getvalue())


if __name__ == "__main__":
    unittest.main()
