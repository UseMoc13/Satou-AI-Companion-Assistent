# S6g.0 — PyAV 19 breaks Faster-Whisper 1.2.1

## Actual failure after clean Windows virtualenv migration

User's isolated Python 3.12 environment passed **601/601 unit tests** and
loaded Ollama, Whisper and Piper. However, every live F9 transcription
failed after microphone input:

```text
[Mic] RMS=0.066, peak=0.532, gain=1.00x
[Satou] Voice error: open() got an unexpected keyword argument 'metadata_errors'
```

Package installer chose `faster-whisper==1.2.1` alongside
`av==19.0.2`. Faster-Whisper 1.2.1 calls
`av.open(input_file, mode="r", metadata_errors="ignore")` during audio
decoding. PyAV 19 removed this keyword, so startup and mocked unit
tests succeed but real audio decoding fails.

Upstream report: https://github.com/SYSTRAN/faster-whisper/issues/1589

## Fix and rationale

`requirements-voice.txt` now explicitly pins `av==18.1.0` to avoid
the incompatible resolver pair. **Do not change the STT language mode,
Whisper model, or Ollama/Piper settings to work around a decoding API
error.** The small regression test checks the actual legacy
`metadata_errors` call against a synthetic local WAV without a microphone,
network access, or user data.

## Windows commands

```powershell
git fetch origin
git switch fix/voice-pyav19-compat-s6g0
git pull origin fix/voice-pyav19-compat-s6g0
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-piper.txt
python -m pip check
python -m unittest tests.test_voice_pyav_compat_s6g0 -v
python -m unittest discover -s tests -v
python main.py --voice
```

Verify `python -m pip show av` reports `18.1.0`. Press F9, say
"Halo Satou", then F9 again. Transcription should now proceed past
PyAV decoding; any new exception should be diagnosed separately.

The test suite by itself cannot certify real microphone, transcription
accuracy, or speech playback. Neither this code nor the script
modifies private .env settings or database records.
