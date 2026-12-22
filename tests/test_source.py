"""Fast checks that run without microphone or model dependencies."""
import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class SourceValidationTests(unittest.TestCase):
    def test_application_module_parses(self) -> None:
        source = (ROOT / "src" / "ttfu" / "app.py").read_text(encoding="utf-8")
        ast.parse(source)

    def test_application_keeps_transcription_local(self) -> None:
        source = (ROOT / "src" / "ttfu" / "app.py").read_text(encoding="utf-8")
        self.assertIn("local_files_only=True", source)
        self.assertIn('device="cpu"', source)

    def test_audio_is_not_written_to_a_recording_file(self) -> None:
        source = (ROOT / "src" / "ttfu" / "app.py").read_text(encoding="utf-8")
        self.assertNotIn("wave.open", source)
        self.assertNotIn("soundfile.write", source)


if __name__ == "__main__":
    unittest.main()
