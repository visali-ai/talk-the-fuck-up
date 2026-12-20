""""Minimal Windows push-to-talk application foundation.

Hold F8 to record; release F8 to transcribe locally and type the result.
The Whisper model must already exist on disk. No model or audio is uploaded.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from pynput import keyboard

SAMPLE_RATE = 16_000
CHANNELS = 1
MODEL_PATH = Path(os.environ.get("TTFU_MODEL_PATH", "models/small"))


class TTFUApp:
    def __init__(self) -> None:
        if not MODEL_PATH.is_dir():
            raise FileNotFoundError(
                f"Offline model folder not found: {MODEL_PATH.resolve()}\n"
                "Place a compatible faster-whisper model in this folder before starting TTFU."
            )

        self.model = WhisperModel(
            str(MODEL_PATH), device="cpu", compute_type="int8", local_files_only=True
        )
        self.keyboard = keyboard.Controller()
        self.lock = threading.Lock()
        self.audio_chunks: list[np.ndarray] = []
        self.stream: sd.InputStream | None = None
        self.recording = False
        self.processing = False

        self.root = tk.Tk()
        self.root.title("TTFU")
        self.root.geometry("220x76+40+40")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#202124")
        self.status = tk.Label(
            self.root, text="TTFU · READY\nHold F8 to speak", fg="white",
            bg="#202124", font=("Segoe UI", 10, "bold"), padx=12, pady=12,
        )
        self.status.pack(fill="both", expand=True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.listener = keyboard.Listener(
            on_press=self.on_key_press, on_release=self.on_key_release
        )
        self.listener.start()

    def set_status(self, text: str) -> None:
        self.root.after(0, lambda: self.status.config(text=text))

    def on_key_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        if key == keyboard.Key.f8 and not self.recording and not self.processing:
            self.start_recording()

    def on_key_release(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        if key == keyboard.Key.f8 and self.recording:
            self.stop_recording()

    def audio_callback(self, indata: np.ndarray, frames: int, time_info: object, status: sd.CallbackFlags) -> None:
        if status:
            # Device status is intentionally not logged; spoken content is never logged.
            pass
        with self.lock:
            if self.recording:
                self.audio_chunks.append(indata[:, 0].copy())

    def start_recording(self) -> None:
        try:
            with self.lock:
                self.audio_chunks.clear()
                self.recording = True
            self.stream = sd.InputStream(
                samplerate=SAMPLE_RATE, channels=CHANNELS, dtype="float32",
                callback=self.audio_callback,
            )
            self.stream.start()
            self.set_status("● LISTENING\nRelease F8 to finish")
        except Exception as exc:
            self.recording = False
            self.set_status("ERROR · Microphone unavailable")
            error_text = str(exc)
            self.root.after(
                0, lambda: messagebox.showerror("TTFU microphone error", error_text)
            )

    def stop_recording(self) -> None:
        self.recording = False
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        with self.lock:
            audio = np.concatenate(self.audio_chunks) if self.audio_chunks else np.array([], dtype=np.float32)
            self.audio_chunks.clear()
        if audio.size == 0:
            self.set_status("TTFU · READY\nNo audio captured")
            return
        self.processing = True
        self.set_status("◌ PROCESSING\nTranscribing offline…")
        threading.Thread(target=self.transcribe_and_type, args=(audio,), daemon=True).start()

    def transcribe_and_type(self, audio: np.ndarray) -> None:
        try:
            segments, _info = self.model.transcribe(
                audio, language="en", beam_size=5, vad_filter=True,
            )
            text = "".join(segment.text for segment in segments).strip()
            if text:
                # Direct keyboard typing; clipboard is not used or modified.
                self.keyboard.type(text)
                self.set_status("✓ COMPLETED\nHold F8 to speak again")
            else:
                self.set_status("TTFU · READY\nNo speech detected")
        except Exception as exc:
            self.set_status("ERROR · Transcription failed")
            error_text = str(exc)
            self.root.after(
                0, lambda: messagebox.showerror("TTFU transcription error", error_text)
            )
        finally:
            # Drop the in-memory audio reference as soon as processing ends.
            del audio
            self.processing = False

    def close(self) -> None:
        self.recording = False
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
        self.listener.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    TTFUApp().run()


if __name__ == "__main__":
    main()
