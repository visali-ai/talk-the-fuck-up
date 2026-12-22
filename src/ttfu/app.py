"""Minimal Windows push-to-talk application foundation.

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
        self.closing = False

        self.root = tk.Tk()
        self.root.title("TTFU")
        self.root.geometry("220x76+40+40")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#202124")
        self.status = tk.Label(
            self.root, text="TTFU · READY\nHold Right Ctrl to speak", fg="white",
            bg="#202124", font=("Segoe UI", 10, "bold"), padx=12, pady=12,
        )
        self.status.pack(fill="both", expand=True)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

        self.listener = keyboard.Listener(
            on_press=self.on_key_press, on_release=self.on_key_release
        )
        self.listener.start()

    def set_status(self, text: str) -> None:
        if not self.closing:
            self.root.after(0, lambda: self.status.config(text=text) if not self.closing else None)

    def on_key_press(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        if key == keyboard.Key.ctrl_r:
            with self.lock:
                can_start = not self.recording and not self.processing and not self.closing
            if can_start:
                self.start_recording()

    def on_key_release(self, key: keyboard.Key | keyboard.KeyCode) -> None:
        if key == keyboard.Key.ctrl_r:
            with self.lock:
                should_stop = self.recording and not self.closing
            if should_stop:
                self.stop_recording()

    def audio_callback(
        self, indata: np.ndarray, frames: int, time_info: object,
        status: sd.CallbackFlags,
    ) -> None:
        # Never log audio or device callback details.
        with self.lock:
            if self.recording and not self.closing:
                self.audio_chunks.append(indata[:, 0].copy())

    def start_recording(self) -> None:
        with self.lock:
            if self.recording or self.processing or self.closing:
                return
            self.audio_chunks.clear()
            self.recording = True

        try:
            stream = sd.InputStream(
                samplerate=SAMPLE_RATE, channels=CHANNELS, dtype="float32",
                callback=self.audio_callback,
            )
            stream.start()
            with self.lock:
                if self.closing:
                    stream.stop()
                    stream.close()
                    self.recording = False
                    return
                self.stream = stream
            self.set_status("● LISTENING\nRelease Right Ctrl to finish")
        except Exception as exc:
            with self.lock:
                self.recording = False
                self.audio_chunks.clear()
            self.set_status("ERROR · Microphone unavailable")
            error_text = str(exc)
            if not self.closing:
                self.root.after(
                    0, lambda: messagebox.showerror("TTFU microphone error", error_text)
                )

    def stop_recording(self) -> None:
        with self.lock:
            if not self.recording or self.closing:
                return
            self.recording = False
            stream = self.stream
            self.stream = None

        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()

        with self.lock:
            chunks = self.audio_chunks
            self.audio_chunks = []
            audio = np.concatenate(chunks) if chunks else np.array([], dtype=np.float32)
            self.processing = bool(audio.size)

        if audio.size == 0:
            self.set_status("TTFU · READY\nNo audio captured")
            return

        self.set_status("◌ PROCESSING\nTranscribing offline…")
        threading.Thread(
            target=self.transcribe_audio, args=(audio,), daemon=True
        ).start()

    def transcribe_audio(self, audio: np.ndarray) -> None:
        try:
            segments, _info = self.model.transcribe(
                audio, language="en", beam_size=5, vad_filter=True,
            )
            # faster-whisper yields segments lazily; consume them before releasing audio.
            text = "".join(segment.text for segment in segments).strip()
            if text:
                # Tk and keyboard output are scheduled on the UI thread.
                self.root.after(0, lambda: self.deliver_text(text))
            else:
                self.set_status("TTFU · READY\nNo speech detected")
        except Exception as exc:
            self.set_status("ERROR · Transcription failed")
            error_text = str(exc)
            if not self.closing:
                self.root.after(
                    0, lambda: messagebox.showerror("TTFU transcription error", error_text)
                )
        finally:
            del audio
            with self.lock:
                self.processing = False

    def deliver_text(self, text: str) -> None:
        if self.closing:
            return
        try:
            # Direct keyboard typing; clipboard is not used or modified.
            self.keyboard.type(text)
            self.set_status("✓ COMPLETED\nHold Right Ctrl to speak again")
        except Exception:
            self.set_status("ERROR · Could not type text")

    def close(self) -> None:
        with self.lock:
            self.closing = True
            self.recording = False
            stream = self.stream
            self.stream = None
            self.audio_chunks.clear()

        if stream is not None:
            try:
                stream.stop()
            finally:
                stream.close()
        self.listener.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    TTFUApp().run()


if __name__ == "__main__":
    main()
