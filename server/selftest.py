"""Checks every part of Tinig Studio with the real AI models on this PC.

Run with test.bat. It speaks test sentences, listens to them again with the transcription
model, and checks the words match. The report is saved to data/selftest/report.txt.
"""
import platform
import re
import sys
import time
import traceback

from . import audio, config
from .engines.models import MODELS, device_info

OUT = config.DATA / "selftest"
OUT.mkdir(parents=True, exist_ok=True)
lines: list[str] = []
results: list[tuple[str, bool]] = []


def say(msg: str = ""):
    print(msg, flush=True)
    lines.append(msg)


def words(text: str) -> list[str]:
    return re.findall(r"[a-zñ']+", text.lower())


def match(expected: str, heard: str) -> float:
    exp, got = words(expected), set(words(heard))
    return sum(w in got for w in exp) / max(1, len(exp))


def step(name: str, fn):
    say(f"\n{name}")
    t = time.time()
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, f"{e.__class__.__name__}: {e}"
        lines.append(traceback.format_exc())
    say(f"  {'PASS' if ok else 'FAIL'} ({time.time() - t:.1f} s) {detail}")
    results.append((name, ok))
    return ok


class Quiet:
    def progress(self, msg, frac=None):
        print(f"  ... {msg}", flush=True)


def main():
    say("Tinig Studio self-test")
    say(f"Python {platform.python_version()}, {platform.system()} {platform.release()}")
    info = device_info()
    say(f"Graphics card: {info['gpu']} ({info['vram_gb']} GB)")
    try:
        import torch
        import transformers
        say(f"torch {torch.__version__}, CUDA build {torch.version.cuda}, transformers {transformers.__version__}")
    except Exception as e:
        say(f"Could not import the AI libraries: {e}")

    step("1. Graphics card", lambda: (info["device"] == "cuda",
         "ready" if info["device"] == "cuda" else "no NVIDIA GPU in use, everything will be very slow"))

    def t_ffmpeg():
        a = audio.silence(1.0, 16000)
        audio.save_wav(OUT / "silence.wav", a, 16000)
        back = audio.load_audio(OUT / "silence.wav", 16000)
        return abs(len(back) - 16000) < 400, f"FFmpeg at {audio.ffmpeg_bin()}"
    step("2. Audio tools (FFmpeg)", t_ffmpeg)

    tests = {
        "tl": "Magandang umaga sa inyong lahat. Ako si Tinig, ang bago mong boses.",
        "en": "Good morning everyone. This is a quick test of the new voice studio.",
    }
    made = {}

    def t_load_tts():
        MODELS.tts(Quiet().progress)
        return True, "VoxCPM2 loaded"
    if not step("3. Load the voice model (downloads about 5 GB the first time)", t_load_tts):
        return finish()

    def t_speak(lang):
        def run():
            tts = MODELS.tts()
            t = time.time()
            wav = tts.synth(tests[lang], steps=10)
            secs = len(wav) / tts.sr
            audio.save_wav(OUT / f"speech_{lang}.wav", wav, tts.sr)
            made[lang] = OUT / f"speech_{lang}.wav"
            took = time.time() - t
            pace = (f"{secs / took:.1f}x faster than real time" if took < secs
                    else f"each second of audio took {took / secs:.0f} seconds to make")
            return 1.0 < secs < 20.0, f"{secs:.1f} s of audio, {pace}, saved to {made[lang].name}"
        return run
    step("4. Speak Tagalog", t_speak("tl"))
    step("5. Speak English", t_speak("en"))

    def t_design():
        tts = MODELS.tts()
        wav = tts.synth("Hello, I am a designed voice.", style="An old man, deep and slow", steps=10)
        audio.save_wav(OUT / "design.wav", wav, tts.sr)
        return len(wav) / tts.sr > 0.8, "design.wav"
    step("6. Design a voice from a description", t_design)

    def t_clone():
        if "en" not in made:
            return False, "skipped, English speech failed"
        ref = OUT / "ref.wav"
        audio.prepare_reference(made["en"], ref)
        tts = MODELS.tts()
        wav = tts.synth("Ito ay isang kopya ng boses.", reference_wav=ref, prompt_wav=ref,
                        prompt_text=tests["en"], steps=10)
        audio.save_wav(OUT / "clone.wav", wav, tts.sr)
        return len(wav) / tts.sr > 0.8, "clone.wav (copy of the English test voice speaking Tagalog)"
    step("7. Clone a voice", t_clone)

    def t_listen():
        stt = MODELS.stt(Quiet().progress)
        notes, ok = [], True
        for lang, path in made.items():
            res = stt.transcribe(audio.load_audio(path, 16000), None)
            score = match(tests[lang], res["text"])
            ok &= score >= 0.6
            notes.append(f"\n    {lang}: heard as '{res['language']}', {score:.0%} of words match: \"{res['text']}\"")
        return ok and bool(made), "".join(notes)
    step("8. Transcribe the test speech back (checks the speech is clear)", t_listen)

    def t_translate():
        mt = MODELS.mt(Quiet().progress)
        out = mt.translate(["Good morning, how are you today?"], "en", "tl")[0]
        return bool(out.strip()), f"\"{out}\""
    step("9. Translate English to Tagalog", t_translate)

    finish()


def finish():
    passed = sum(ok for _, ok in results)
    say(f"\n{passed} of {len(results)} checks passed.")
    if passed == len(results):
        say("Everything works. Listen to the files in data\\selftest to hear the quality.")
    else:
        say("Something failed. Send the report file to Claude: data\\selftest\\report.txt")
    (OUT / "report.txt").write_text("\n".join(lines), encoding="utf-8")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main() or 0)
