"""The actual features: speech, voice cloning, voice design, transcription and dubbing."""
import json
import re
import shutil
import time
from pathlib import Path

import numpy as np

from . import audio, config, store
from .engines.models import MODELS

SAMPLE_LINES = {
    "en": "Hi, this is my voice in Tinig Studio. Give me any script and I'll read it the way you want.",
    "tl": "Kumusta! Ito ang boses ko sa Tinig Studio. Ibigay mo lang ang script at babasahin ko ito nang maayos.",
}


def sample_line(lang: str | None) -> str:
    return SAMPLE_LINES.get(lang or "en", SAMPLE_LINES["en"])


# ------------------------------------------------------------------ helpers
def DESIGN_STEPS() -> int:
    """Voice design previews use a bit more care on a graphics card, and Fast on a processor."""
    from .engines.models import device_info
    return config.QUALITY_STEPS["fast"] if device_info()["device"] == "cpu" else 12


class Eta:
    """Estimates time left from how long the finished parts took, weighted by text length."""
    def __init__(self, sizes: list[int]):
        self.sizes, self.done, self.start = sizes, 0, time.time()

    def text(self) -> str:
        if self.done == 0:
            return ""
        spent = time.time() - self.start
        left = spent / sum(self.sizes[:self.done]) * sum(self.sizes[self.done:])
        if left < 45:
            return ", almost done"
        mins = round(left / 60)
        return f", about {mins} min left" if mins < 90 else f", about {left / 3600:.1f} hours left"



def peaks(wav: np.ndarray, n: int = 160) -> list[float]:
    if len(wav) == 0:
        return [0.0] * n
    bins = np.array_split(np.abs(wav), n)
    p = np.array([b.max() if len(b) else 0.0 for b in bins])
    top = p.max() or 1.0
    return [round(float(x / top), 3) for x in p]


def trim_silence(wav: np.ndarray, sr: int, threshold: float = 0.012, pad: float = 0.05) -> np.ndarray:
    if len(wav) == 0:
        return wav
    win = max(1, int(sr * 0.01))
    env = np.convolve(np.abs(wav), np.ones(win) / win, mode="same")
    idx = np.where(env > threshold * (np.abs(wav).max() or 1) * 4)[0]
    if len(idx) == 0:
        return wav
    a = max(0, idx[0] - int(pad * sr))
    b = min(len(wav), idx[-1] + int(pad * sr))
    return wav[a:b]


_PAUSE = re.compile(r"\[pause(?:\s+([\d.]+)\s*s?)?\]|<break\s+time=\"([\d.]+)s\"\s*/>", re.I)


def split_script(text: str, max_chars: int = 240) -> list[tuple[str, float]]:
    """Split a script into (chunk, pause_after_seconds) pieces the model can read well.
    Supports [pause], [pause 1.5s] and <break time="1s"/> for manual pauses."""
    pieces: list[tuple[str, float]] = []
    pos = 0
    parts = []
    for m in _PAUSE.finditer(text):
        parts.append((text[pos:m.start()], float(m.group(1) or m.group(2) or 0.8)))
        pos = m.end()
    parts.append((text[pos:], 0.0))

    for body, manual_pause in parts:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        for pi, para in enumerate(paragraphs):
            para = re.sub(r"\s+", " ", para)
            # Latin punctuation needs a following space; CJK punctuation doesn't use spaces.
            sentences = [x for x in re.split(r"(?<=[.!?…])\s+|(?<=[。！？])", para) if x.strip()]
            buf = ""
            chunks = []
            for s in sentences:
                if len(s) > max_chars:  # very long sentence: break at commas, then words
                    for frag in re.split(r"(?<=[,;:])\s+", s):
                        while len(frag) > max_chars:
                            cut = frag.rfind(" ", 0, max_chars)
                            cut = cut if cut > 40 else max_chars
                            chunks.append(frag[:cut].strip()); frag = frag[cut:].strip()
                        if frag:
                            chunks.append(frag)
                    continue
                if len(buf) + len(s) + 1 <= max_chars:
                    sep = "" if re.match(r"[\u3000-\u9fff\uac00-\ud7af]", s) else " "
                    buf = f"{buf}{sep}{s}".strip()
                else:
                    if buf:
                        chunks.append(buf)
                    buf = s
            if buf:
                chunks.append(buf)
            for ci, c in enumerate(chunks):
                last_in_para = ci == len(chunks) - 1
                pieces.append((c, 0.55 if last_in_para else 0.18))
        if pieces and manual_pause:
            pieces[-1] = (pieces[-1][0], manual_pause)
    if pieces:
        pieces[-1] = (pieces[-1][0], 0.0)
    return pieces


def voice_conditioning(voice: dict | None, closest: bool = True) -> dict:
    if not voice:
        return {}
    d = store.voice_dir(voice["id"])
    ref = d / "ref.wav"
    if not ref.exists():
        return {}
    cond = {"reference_wav": ref}
    if closest and voice.get("prompt_text"):
        cond.update(prompt_wav=ref, prompt_text=voice["prompt_text"])
    return cond


def _save_output(wav: np.ndarray, sr: int, folder: Path, stem: str) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    wav_path = folder / f"{stem}.wav"
    mp3_path = folder / f"{stem}.mp3"
    audio.save_wav(wav_path, wav, sr)
    audio.to_mp3(wav_path, mp3_path)
    return wav_path, mp3_path


# ------------------------------------------------------------------ text to speech
def generate_speech(job, text: str, voice_id: str | None, style: str = "", speed: float = 1.0,
                    quality: str = "balanced", guidance: float = 2.0, closest: bool = True) -> dict:
    text = (text or "").strip()
    if not re.sub(_PAUSE, "", text).strip():
        raise ValueError("Write some text first.")
    voice = store.get_voice(voice_id) if voice_id else None
    if voice_id and not voice:
        raise ValueError("That voice no longer exists. Pick another one.")
    tts = MODELS.tts(job.progress)
    sr = tts.sr
    steps = config.QUALITY_STEPS.get(quality, 10)
    cond = voice_conditioning(voice, closest)
    pieces = split_script(text)
    out = []
    eta = Eta([len(c) + 20 for c, _ in pieces])
    for i, (chunk, pause) in enumerate(pieces):
        job.progress(f"Speaking part {i + 1} of {len(pieces)}{eta.text()}", i / max(1, len(pieces)))
        wav = tts.synth(chunk, style=style or None, cfg=guidance, steps=steps, **cond)
        eta.done += 1
        out.append(audio.fade(trim_silence(wav, sr), sr))
        if pause:
            out.append(audio.silence(pause, sr))
    job.progress("Polishing the audio", 0.95)
    wav = np.concatenate(out) if out else audio.silence(0.5, sr)
    wav = audio.change_speed(wav, sr, float(speed))
    wav = audio.loudness_normalize(wav, sr)
    item_id = store.new_id("gen")
    wav_path, mp3_path = _save_output(wav, sr, config.OUTPUTS_DIR / time.strftime("%Y-%m"), item_id)
    item = {
        "id": item_id, "kind": "speech", "text": text,
        "voice_id": voice["id"] if voice else None,
        "voice_name": voice["name"] if voice else "Default voice",
        "style": style, "speed": speed, "quality": quality,
        "duration": round(len(wav) / sr, 2),
        "wav": store.url_for(wav_path), "mp3": store.url_for(mp3_path),
        "peaks": peaks(wav),
    }
    return store.add_history(item)


# ------------------------------------------------------------------ voice cloning
def clone_voice(job, upload_path: str, name: str, transcript: str = "", language: str = "en",
                clean: bool = True, description: str = "") -> dict:
    voice_id = store.new_id("voice")
    d = store.voice_dir(voice_id)
    d.mkdir(parents=True, exist_ok=True)
    try:
        job.progress("Cleaning up your sample", 0.05)
        ref = d / "ref.wav"
        audio.prepare_reference(upload_path, ref, max_seconds=30, clean=clean)
        ref_audio = audio.load_audio(ref, 16000)
        seconds = len(ref_audio) / 16000
        if seconds < 3:
            raise ValueError(f"The sample has only {seconds:.1f} seconds of speech. Use at least 5 seconds; 10 to 30 is best.")
        transcript = (transcript or "").strip()
        if not transcript:
            stt = MODELS.stt(job.progress)
            job.progress("Writing down what was said in the sample", 0.35)
            res = stt.transcribe(ref_audio, language or None)
            transcript = res["text"]
            language = language or res.get("language") or "en"
        tts = MODELS.tts(job.progress)
        job.progress("Making a preview in the new voice", 0.7)
        meta = {"id": voice_id, "name": name.strip() or "My voice", "kind": "cloned",
                "language": language, "description": description.strip(),
                "prompt_text": transcript, "sample_seconds": round(seconds, 1)}
        wav = tts.synth(sample_line(language), **voice_conditioning(meta, True))
        wav = audio.loudness_normalize(audio.fade(trim_silence(wav, tts.sr), tts.sr), tts.sr)
        _save_output(wav, tts.sr, d, "preview")
        meta["peaks"] = peaks(wav, 48)
        return store.save_voice(meta)
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise


# ------------------------------------------------------------------ voice design
def design_previews(job, description: str, text: str, count: int = 3, language: str = "en") -> list[dict]:
    description = (description or "").strip()
    if len(description) < 10:
        raise ValueError("Describe the voice in a bit more detail, for example its age, gender, accent, tone and pace.")
    text = (text or "").strip() or sample_line(language)
    count = max(1, min(4, int(count)))
    tts = MODELS.tts(job.progress)
    results = []
    eta = Eta([1] * count)
    for i in range(count):
        job.progress(f"Designing option {i + 1} of {count}{eta.text()}", i / count)
        wav = tts.synth(text, style=description, steps=DESIGN_STEPS())
        wav = audio.loudness_normalize(audio.fade(trim_silence(wav, tts.sr), tts.sr), tts.sr)
        pid = store.new_id("prev")
        folder = config.PREVIEWS_DIR / pid
        wav_path, mp3_path = _save_output(wav, tts.sr, folder, "preview")
        (folder / "info.json").write_text(json.dumps(
            {"description": description, "text": text, "language": language}), encoding="utf-8")
        eta.done += 1
        results.append({"preview_id": pid, "url": store.url_for(mp3_path),
                        "duration": round(len(wav) / tts.sr, 2), "peaks": peaks(wav, 120)})
    return results


def save_designed_voice(preview_id: str, name: str) -> dict:
    folder = config.PREVIEWS_DIR / preview_id
    info_path = folder / "info.json"
    if not info_path.exists():
        raise ValueError("That preview has expired. Design the voice again.")
    info = json.loads(info_path.read_text(encoding="utf-8"))
    voice_id = store.new_id("voice")
    d = store.voice_dir(voice_id)
    d.mkdir(parents=True, exist_ok=True)
    audio.prepare_reference(folder / "preview.wav", d / "ref.wav", max_seconds=30, clean=False)
    shutil.copy(folder / "preview.wav", d / "preview.wav")
    shutil.copy(folder / "preview.mp3", d / "preview.mp3")
    wav = audio.load_audio(folder / "preview.wav", 16000)
    meta = {"id": voice_id, "name": name.strip() or "Designed voice", "kind": "designed",
            "language": info.get("language", "en"), "description": info["description"],
            "prompt_text": info["text"], "peaks": peaks(wav, 48)}
    return store.save_voice(meta)


STARTER_VOICES = [
    {"name": "Paolo", "language": "tl", "description": "A Filipino man in his late twenties, warm and friendly baritone, relaxed conversational pace, like a vlogger talking to friends"},
    {"name": "Bea", "language": "tl", "description": "A young Filipina woman, bright and cheerful, clear voice, upbeat pace, like a lifestyle host"},
    {"name": "Lola Ising", "language": "tl", "description": "An elderly Filipina grandmother, soft and gentle, slightly slow, kind and wise storytelling tone"},
    {"name": "Marcus", "language": "en", "description": "A deep male narrator voice, calm and cinematic, slow deliberate pace, documentary style"},
    {"name": "Ivy", "language": "en", "description": "A young woman with a soft, intimate voice, quiet and poetic, perfect for reading poems late at night"},
    {"name": "Rico", "language": "en", "description": "An energetic male announcer, punchy and excited, fast pace, made for short product ads"},
]


def create_starter_voices(job) -> list[dict]:
    tts = MODELS.tts(job.progress)
    made = []
    for i, p in enumerate(STARTER_VOICES):
        job.progress(f"Creating {p['name']} ({i + 1} of {len(STARTER_VOICES)})", i / len(STARTER_VOICES))
        text = sample_line(p["language"])
        wav = tts.synth(text, style=p["description"], steps=DESIGN_STEPS())
        wav = audio.loudness_normalize(audio.fade(trim_silence(wav, tts.sr), tts.sr), tts.sr)
        voice_id = store.new_id("voice")
        d = store.voice_dir(voice_id)
        _save_output(wav, tts.sr, d, "preview")
        audio.prepare_reference(d / "preview.wav", d / "ref.wav", clean=False)
        made.append(store.save_voice({"id": voice_id, "name": p["name"], "kind": "starter",
                                      "language": p["language"], "description": p["description"],
                                      "prompt_text": text, "peaks": peaks(wav, 48)}))
    return made


# ------------------------------------------------------------------ transcription
def _ts(t: float, sep: str = ",") -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_srt(segments, key="text") -> str:
    return "\n".join(f"{i}\n{_ts(s['start'])} --> {_ts(s['end'])}\n{s[key].strip()}\n"
                     for i, s in enumerate(segments, 1))


def to_vtt(segments, key="text") -> str:
    body = "\n".join(f"{_ts(s['start'], '.')} --> {_ts(s['end'], '.')}\n{s[key].strip()}\n"
                     for s in segments)
    return "WEBVTT\n\n" + body


def transcribe_file(job, path: str, language: str | None, filename: str) -> dict:
    job.progress("Reading the file", 0.05)
    a = audio.load_audio(path, 16000)
    if len(a) < 1600:
        raise ValueError("This file has no audio we could read.")
    stt = MODELS.stt(job.progress)
    job.progress("Listening and writing it down", 0.3)
    res = stt.transcribe(a, language or None)
    tid = store.new_id("txt")
    folder = config.OUTPUTS_DIR / "transcripts" / tid
    folder.mkdir(parents=True, exist_ok=True)
    stem = store.safe_name(Path(filename).stem, "transcript")
    (folder / f"{stem}.txt").write_text(res["text"], encoding="utf-8")
    (folder / f"{stem}.srt").write_text(to_srt(res["segments"]), encoding="utf-8")
    (folder / f"{stem}.vtt").write_text(to_vtt(res["segments"]), encoding="utf-8")
    result = {"id": tid, "filename": filename, "language": res.get("language"),
              "duration": round(len(a) / 16000, 2), "text": res["text"],
              "segments": res["segments"],
              "files": {ext: store.url_for(folder / f"{stem}.{ext}") for ext in ("txt", "srt", "vtt")}}
    store.add_history({"id": tid, "kind": "transcript", "text": res["text"][:400],
                       "voice_name": filename, "duration": result["duration"],
                       "files": result["files"]})
    return result


# ------------------------------------------------------------------ dubbing
def _project_path(pid: str) -> Path:
    return config.DUB_DIR / pid / "project.json"


def load_project(pid: str) -> dict:
    p = _project_path(pid)
    if not p.exists():
        raise ValueError("That dubbing project was not found.")
    return json.loads(p.read_text(encoding="utf-8"))


def _save_project(proj: dict):
    _project_path(proj["id"]).write_text(json.dumps(proj, ensure_ascii=False, indent=2), encoding="utf-8")


def dub_prepare(job, path: str, filename: str, source: str | None, target: str) -> dict:
    if target not in config.LANG_BY_CODE:
        raise ValueError("Pick a language to dub into.")
    pid = store.new_id("dub")
    d = config.DUB_DIR / pid
    d.mkdir(parents=True)
    ext = Path(filename).suffix or ".bin"
    src_file = d / f"source{ext}"
    shutil.move(path, src_file)
    job.progress("Reading the file", 0.05)
    a = audio.load_audio(src_file, 16000)
    stt = MODELS.stt(job.progress)
    job.progress("Writing down what is said", 0.25)
    res = stt.transcribe(a, source or None)
    source = source or res.get("language")
    if source not in config.LANG_BY_CODE:
        heard = config.whisper_language_name(source)
        if heard:
            raise ValueError(f"This sounds like {heard}, which Tinig can't dub from. If that's wrong, choose the spoken language in From and try again.")
        raise ValueError("The spoken language couldn't be detected. Choose it in From and try again.")
    segs = res["segments"]
    if not segs:
        raise ValueError("No speech was found in this file.")
    if source == target:
        translations = [s["text"] for s in segs]
    else:
        mt = MODELS.mt(job.progress)
        job.progress("Translating", 0.7)
        translations = mt.translate([s["text"] for s in segs], source, target)
    proj = {"id": pid, "filename": filename, "source_file": src_file.name,
            "is_video": audio.has_video(src_file), "source": source, "target": target,
            "duration": round(len(a) / 16000, 2), "created": time.time(),
            "segments": [{"id": i, "start": s["start"], "end": s["end"], "text": s["text"],
                          "translation": t} for i, (s, t) in enumerate(zip(segs, translations))],
            "outputs": None}
    _save_project(proj)
    return proj


def _speaker_reference(src_file: Path, segments: list[dict], out: Path, max_seconds: float = 18.0):
    """Collect the clearest stretches of the original speaker to clone their voice."""
    a = audio.load_audio(src_file, 16000)
    usable = sorted([s for s in segments if s["end"] - s["start"] >= 1.2],
                    key=lambda s: s["end"] - s["start"], reverse=True)
    parts, total = [], 0.0
    for s in usable or segments:
        clip = a[int(s["start"] * 16000):int(s["end"] * 16000)]
        if len(clip) == 0:
            continue
        parts += [clip, audio.silence(0.2, 16000)]
        total += len(clip) / 16000
        if total >= max_seconds:
            break
    if not parts:
        raise ValueError("Could not find clear speech to copy the speaker's voice. Choose a voice from your library instead.")
    raw = out.with_name("speaker_raw.wav")
    audio.save_wav(raw, np.concatenate(parts), 16000)
    audio.prepare_reference(raw, out, max_seconds=30, clean=True)


def dub_render(job, pid: str, segments: list[dict] | None, voice_id: str | None,
               original_volume: float = 0.12, quality: str = "balanced") -> dict:
    proj = load_project(pid)
    if segments:
        by_id = {s["id"]: s for s in segments}
        for s in proj["segments"]:
            if s["id"] in by_id:
                s["translation"] = by_id[s["id"]].get("translation", s["translation"])
    d = config.DUB_DIR / pid
    src_file = d / proj["source_file"]
    tts = MODELS.tts(job.progress)
    sr = tts.sr
    if voice_id:
        voice = store.get_voice(voice_id)
        if not voice:
            raise ValueError("That voice no longer exists.")
        cond = voice_conditioning(voice, closest=False)
    else:
        job.progress("Learning the original speaker's voice", 0.03)
        ref = d / "speaker_ref.wav"
        _speaker_reference(src_file, proj["segments"], ref)
        cond = {"reference_wav": ref}
    segs = [s for s in proj["segments"] if s["translation"].strip()]
    track = np.zeros(int((proj["duration"] + 3) * sr), dtype=np.float32)
    steps = config.QUALITY_STEPS.get(quality, 10)
    eta = Eta([len(x["translation"]) + 20 for x in segs])
    for i, s in enumerate(segs):
        job.progress(f"Dubbing line {i + 1} of {len(segs)}{eta.text()}", 0.05 + 0.85 * i / max(1, len(segs)))
        wav = trim_silence(tts.synth(s["translation"], steps=steps, **cond), sr)
        eta.done += 1
        target = max(0.4, s["end"] - s["start"])
        nxt = segs[i + 1]["start"] if i + 1 < len(segs) else proj["duration"] + 1.0
        room = max(target, min(nxt - s["start"], target * 1.25))
        length = len(wav) / sr
        if length > room:
            wav = audio.change_speed(wav, sr, min(1.45, length / room))
        wav = audio.fade(wav, sr, 15)
        a = int(s["start"] * sr)
        b = min(len(track), a + len(wav))
        track[a:b] += wav[:b - a]
    job.progress("Mixing", 0.93)
    original = audio.load_audio(src_file, sr) * float(original_volume)
    n = max(len(track), len(original))
    mix = np.zeros(n, dtype=np.float32)
    mix[:len(track)] += track
    mix[:len(original)] += original
    mix = mix[: int((proj["duration"] + 0.5) * sr)]
    mix = audio.loudness_normalize(mix, sr)
    stamp = time.strftime("%Y%m%d-%H%M%S") + "-" + store.new_id("r")[-4:]
    lang = proj["target"]
    wav_path, mp3_path = _save_output(mix, sr, d, f"dub_{lang}_{stamp}")
    srt_path = d / f"subtitles_{lang}_{stamp}.srt"
    srt_path.write_text(to_srt(proj["segments"], "translation"), encoding="utf-8")
    outputs = {"audio": store.url_for(mp3_path), "wav": store.url_for(wav_path),
               "srt": store.url_for(srt_path), "video": None}
    if proj["is_video"]:
        job.progress("Putting the new audio on your video", 0.97)
        mp4 = d / f"dub_{lang}_{stamp}.mp4"
        audio.mux_video(src_file, wav_path, mp4)
        outputs["video"] = store.url_for(mp4)
    proj["outputs"] = outputs
    _save_project(proj)
    store.add_history({"id": store.new_id("dubh"), "kind": "dub",
                       "text": " ".join(s["translation"] for s in segs)[:400],
                       "voice_name": f"{proj['filename']} → {config.LANG_BY_CODE[lang]['name']}",
                       "duration": round(len(mix) / sr, 2), "mp3": outputs["audio"],
                       "wav": outputs["wav"], "files": outputs, "peaks": peaks(mix)})
    return proj
