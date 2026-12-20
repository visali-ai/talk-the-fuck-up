# Talk the Fuck Up (TTFU)

**Your voice. Your words. Your screen.**

TTFU is a free, open-source, privacy-first Windows voice typing tool. Hold a button, speak, release, and your words are typed into the focused application.

## Current development status

The `development` branch contains the first application foundation. It is an early development build, not yet a tested release.

### Current implementation

- Global **F8** push-to-talk key.
- Microphone capture in memory.
- Local transcription using a pre-downloaded faster-whisper model.
- Direct keyboard output; the clipboard is not used.
- Small always-on-top status window.

### Privacy approach

- Transcription runs locally on the computer.
- The app does not call a cloud transcription API.
- Audio is held in memory during recording and processing, then released.
- No audio or transcript history is intentionally saved by the app.
- The model must be present locally; the app is configured not to download it.

## Development setup (Windows)

Use Python 3.11 or 3.12 (64-bit). From the repository folder:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Place a compatible **multilingual faster-whisper `small` model directory** at `models/small`. The model is not included in Git because it is large. TTFU will not download it automatically.

Start the app:

```powershell
$env:TTFU_MODEL_PATH = "models/small"
python -m src.ttfu.app
```

Hold **F8** to record and release it to transcribe and type. Keep the destination text field focused before speaking.

## Important limitations in this first build

- F8 is the initial hard-coded shortcut; configurable keyboard and mouse buttons are not implemented yet.
- The floating window's focus behaviour and direct typing need verification across Windows applications.
- Microphone selection, device recovery, packaging, installer, and automated tests are not implemented yet.
- Recognition quality, latency, CPU/RAM use, and Indian English performance have not yet been benchmarked.

Do not treat this development build as production-ready. These behaviours must be tested on Windows before release.

## Project principles

Free core functionality. Offline processing. No accounts. No cloud transcription. No audio or transcript history. Minimal interface. One job, done well.

## License

License selection is pending; no licence has been added yet.
