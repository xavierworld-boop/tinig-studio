"""Audio helpers built on FFmpeg (bundled through imageio-ffmpeg, so nothing extra to install)."""
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf


def ffmpeg_bin() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _run(args, input_bytes=None) -> bytes:
    cmd = [ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    proc = subprocess.run(cmd, input=input_bytes, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError("FFmpeg failed: " + proc.stderr.decode(errors="ignore")[-600:])
    return proc.stdout


def load_audio(path, sr: int = 16000, max_seconds: float | None = None) -> np.ndarray:
    """Decode any audio or video file to a mono float32 array at `sr`."""
    args = ["-i", path]
    if max_seconds:
        args += ["-t", f"{max_seconds:.2f}"]
    args += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "pipe:1"]
    try:
        raw = _run(args)
    except RuntimeError:
        raise ValueError("This file has no audio Tinig can read. Use an audio or video file like MP3, WAV, M4A or MP4.")
    return np.frombuffer(raw, dtype=np.float32).copy()


def save_wav(path, audio: np.ndarray, sr: int):
    audio = np.clip(np.asarray(audio, dtype=np.float32), -1.0, 1.0)
    sf.write(str(path), audio, sr, subtype="PCM_16")


def prepare_reference(src, dst, max_seconds: float = 30.0, clean: bool = True):
    """Turn an uploaded or recorded sample into a clean 16 kHz mono WAV for cloning."""
    filters = ["aresample=16000", "highpass=f=70", "lowpass=f=7800"]
    if clean:
        filters.append("afftdn=nf=-25")
    # Trim long silences at the start and end.
    filters += [
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15",
        "areverse",
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.15",
        "areverse",
    ]
    try:
        raw = _run(["-i", src, "-vn", "-t", f"{max_seconds:.2f}", "-ac", "1", "-af", ",".join(filters),
                    "-ar", "16000", "-f", "f32le", "pipe:1"])
    except RuntimeError:
        raise ValueError("This file has no audio Tinig can read. Use an audio or video file like MP3, WAV, M4A or MP4.")
    audio = np.frombuffer(raw, dtype=np.float32).copy()
    save_wav(dst, loudness_normalize(audio, 16000, target_db=-20.0), 16000)


def change_speed(audio: np.ndarray, sr: int, factor: float) -> np.ndarray:
    """Speed up (>1) or slow down (<1) without changing pitch."""
    if abs(factor - 1.0) < 0.01 or len(audio) == 0:
        return audio
    chain = []
    f = factor
    while f > 2.0:
        chain.append("atempo=2.0"); f /= 2.0
    while f < 0.5:
        chain.append("atempo=0.5"); f /= 0.5
    chain.append(f"atempo={f:.4f}")
    raw = _run(["-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
                "-af", ",".join(chain), "-f", "f32le", "pipe:1"],
               input_bytes=np.asarray(audio, dtype=np.float32).tobytes())
    return np.frombuffer(raw, dtype=np.float32).copy()


def loudness_normalize(audio: np.ndarray, sr: int, target_db: float = -14.0) -> np.ndarray:
    """Even out the level of speech to about -16 LUFS, the level social apps play voice at,
    with a gentle peak limiter so it never distorts."""
    audio = np.asarray(audio, dtype=np.float32)
    if len(audio) < sr // 10:
        return audio
    peak = float(np.abs(audio).max())
    if peak < 1e-5:
        return audio
    frame = max(1, sr // 50)
    n = len(audio) // frame
    rms_frames = np.sqrt(np.mean(audio[: n * frame].reshape(n, frame) ** 2, axis=1) + 1e-12)
    active = rms_frames[rms_frames > rms_frames.max() * 0.1]
    rms = float(np.sqrt(np.mean(active ** 2))) if len(active) else float(rms_frames.mean())
    out = audio * (10 ** (target_db / 20) / max(rms, 1e-6))
    knee = 0.8
    mag = np.abs(out)
    over = mag > knee
    out[over] = np.sign(out[over]) * (knee + (1 - knee) * np.tanh((mag[over] - knee) / (1 - knee)))
    return out * 0.93


def to_mp3(wav_path, mp3_path, bitrate: str = "192k"):
    _run(["-i", wav_path, "-codec:a", "libmp3lame", "-b:a", bitrate, mp3_path])


def has_video(path) -> bool:
    proc = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", str(path)], capture_output=True)
    lines = proc.stderr.decode(errors="ignore").splitlines()
    # Cover art inside an MP3 or M4A shows up as a video stream; it isn't a real video.
    return any("Video:" in l and "attached pic" not in l for l in lines)


def mux_video(video_path, audio_path, out_path):
    """Put a new audio track on a video, keeping the picture untouched."""
    _run(["-i", video_path, "-i", audio_path, "-map", "0:v:0", "-map", "1:a:0",
          "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out_path])


def silence(seconds: float, sr: int) -> np.ndarray:
    return np.zeros(int(max(0.0, seconds) * sr), dtype=np.float32)


def fade(audio: np.ndarray, sr: int, ms: float = 8.0) -> np.ndarray:
    n = min(len(audio) // 2, int(sr * ms / 1000))
    if n <= 1:
        return audio
    audio = audio.copy()
    ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
    audio[:n] *= ramp
    audio[-n:] *= ramp[::-1]
    return audio


def temp_wav() -> str:
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    f.close()
    return f.name
