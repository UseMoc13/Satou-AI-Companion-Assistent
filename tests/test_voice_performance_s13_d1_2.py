"""Numerical regressions for faster native DSP and lossless edge handling."""
import math
import tempfile
import threading
import unittest
from collections import deque
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import wave

import numpy as np

from satou.voice.voice_dsp import sinc_resample, _sinc_table, limit, mix
from satou.voice.voice_layers import VoiceLayers, Layer
from satou.voice.supertonic_silence import trim_excess_wav_silence
from satou.voice.supertonic_live import speak_supertonic_stream


def reference_sinc(x, factor, length):
    cutoff = min(1., 1./factor)
    radius = math.ceil(16/cutoff)
    offsets = np.arange(-radius+1, radius+1)
    centers = np.arange(length)*factor
    indices = np.floor(centers).astype(np.int64)[:,None] + offsets
    distance = indices - centers[:,None]
    kernel = np.sinc(distance*cutoff)*np.where(
        np.abs(distance)<radius, .5+.5*np.cos(np.pi*distance/radius), 0.)
    kernel /= kernel.sum(axis=1, keepdims=True)
    valid = (indices>=0)&(indices<len(x))
    values = np.where(valid, x[np.clip(indices,0,len(x)-1)],0.)
    return np.sum(kernel*values,axis=1)


def reference_limiter(x, rate, ceiling=.945):
    ahead = max(1, round(rate*.0025))
    release = math.exp(-1/(.06*rate))
    gain = 1.
    output = []
    for i, value in enumerate(x):
        peak = max(np.abs(x[i:i+ahead+1]))
        target = min(1., ceiling/max(peak,1e-12))
        gain = min(target,1-(1-gain)*release)
        output.append(value*gain)
    return np.array(output)


def write_wav(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(np.asarray(samples,dtype="<i2").tobytes())


def read_wav(path):
    with wave.open(str(path),"rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()),dtype="<i2")


class VoicePerformanceTests(unittest.TestCase):
    def test_phase_cache_matches_reference(self):
        x = .7*np.sin(np.arange(10000)*.11)+.2*np.sin(np.arange(10000)*.53)
        for factor in (.5, .865, 1., 1.123, 2.):
            with self.subTest(factor=factor):
                target = 5000
                np.testing.assert_allclose(sinc_resample(x,factor,target),
                    reference_sinc(x,factor,target), atol=.001,rtol=0)

    def test_phase_cache_is_bounded_and_readonly(self):
        _sinc_table.cache_clear()
        try:
            a = _sinc_table(1.123)
            self.assertIs(a, _sinc_table(1.123))
            self.assertFalse(a[0].flags.writeable)
            self.assertFalse(a[1].flags.writeable)
            for f in np.linspace(.5,2.,20):
                _sinc_table(float(f))
            self.assertLessEqual(_sinc_table.cache_info().currsize,16)
        finally:
            _sinc_table.cache_clear()

    def test_identity_and_silence_preserved(self):
        x=np.linspace(-.5,.5,4111)
        np.testing.assert_array_equal(sinc_resample(x,1.,len(x)),x)
        np.testing.assert_array_equal(sinc_resample(np.zeros(4000),1.123,5000),np.zeros(5000))

    def test_limiter_equivalence_across_frame_and_release_boundaries(self):
        rng=np.random.default_rng(13)
        for rate in (16000,24000,48000):
            for n in (1,61,62,4095,4096,4097,8193):
                x=rng.normal(0,.8,n)
                np.testing.assert_allclose(limit(x,rate),
                    reference_limiter(x,rate),atol=1e-12,rtol=0)
                self.assertLessEqual(np.max(np.abs(limit(x,rate))),.945+1e-12)

    def test_duplicate_pitch_layers_reuse_signal(self):
        x=np.linspace(-.1,.1,2400)
        layers=VoiceLayers(True, Layer(2,0,.2), Layer(2,10,.3), "native")
        with patch("satou.voice.voice_dsp.pitch_shift", side_effect=lambda samples,*args,**kwargs: samples.copy()) as shift:
            y=mix(x,24000,layers)
        self.assertEqual(shift.call_count,2)  # main + one unique nonzero pitch
        expected=np.pad(x,(0,240))
        expected[:len(x)]+=.2*x
        expected[240:240+len(x)]+=.3*x
        np.testing.assert_allclose(y,expected,atol=1e-12)

    def test_conservative_trim_preserves_even_one_lsb(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"quiet.wav"
            signal=np.concatenate([np.zeros(8400),np.ones(4800),np.full(2400,20000),
                                   -np.ones(4800),np.zeros(8400)]).astype("<i2")
            write_wav(path,signal)
            trim_excess_wav_silence(path,80,conservative=True)
            np.testing.assert_array_equal(read_wav(path),
                signal[4800:-4800])

    def test_short_managed_chunk_bypasses_trimming(self):
        signal=np.concatenate([np.zeros(8400),np.full(2400,20000),np.zeros(8400)]).astype("<i2")
        heard=[]
        def synth(text,lang,path,settings,cancel):
            write_wav(path,signal)
            return True
        def play(path,cancel,callback):
            heard.append(read_wav(path))
        cfg=SimpleNamespace(character_id="capri",tts_chunk_chars=145,
            supertonic_language="id",language="id",supertonic_volume_gain=1,
            supertonic_trim_edge_silence_ms=80,profile=False)
        with patch("satou.voice.runtime_style.preset_for",return_value=None):
            result=speak_supertonic_stream(iter(["Namaku Capri."]),cfg,threading.Event(),
                synth=synth,player=play)
        self.assertTrue(result["complete"])
        np.testing.assert_array_equal(heard[0],np.concatenate([signal,np.zeros(2400)]))


if __name__=="__main__":
    unittest.main()
