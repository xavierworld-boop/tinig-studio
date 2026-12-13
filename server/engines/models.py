"""Loads the AI models on first use and frees graphics memory when switching on smaller GPUs.

Models used (all free, run fully on your PC):
  - Speech, voice design, voice cloning: VoxCPM2 (Apache-2.0, ~8 GB VRAM, 48 kHz output)
  - Transcription: Whisper large-v3-turbo (MIT)
  - Translation for dubbing: NLLB-200 distilled 600M (CC-BY-NC: personal/non-commercial use)
"""
import gc
import os
import re
import threading

import numpy as np

from .. import config


def _torch():
    import torch
    return torch


def device_info() -> dict:
    if config.MOCK:
        return {"device": "mock", "gpu": "Test mode (no AI models)", "vram_gb": 0, "ok": True}
    try:
        torch = _torch()
    except Exception:
        return {"device": "missing", "gpu": "PyTorch is not installed", "vram_gb": 0, "ok": False}
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        vram = round(p.total_memory / 1024 ** 3, 1)
        return {"device": "cuda", "gpu": p.name, "vram_gb": vram, "ok": vram >= 7.5}
    return {"device": "cpu", "gpu": "No NVIDIA GPU found, running on CPU (very slow)", "vram_gb": 0, "ok": False}


class Models:
    def __init__(self):
        self._lock = threading.RLock()
        self._tts = None
        self._stt = None
        self._mt = None

    # ---------- memory management ----------
    def _small_gpu(self) -> bool:
        """True when memory is tight: processor-only PCs, or graphics cards under 14 GB.
        Then only one AI model stays loaded at a time, so Windows never has to swap to disk."""
        info = device_info()
        return info["device"] == "cpu" or (info["device"] == "cuda" and info["vram_gb"] < 14)

    def _free(self, *names):
        for n in names:
            setattr(self, n, None)
        gc.collect()
        try:
            torch = _torch()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    def loaded(self) -> dict:
        return {"speech": self._tts is not None, "transcribe": self._stt is not None,
                "translate": self._mt is not None}

    # ---------- getters ----------
    def tts(self, progress=None):
        with self._lock:
            if self._tts is None:
                if self._small_gpu():
                    self._free("_stt", "_mt")
                if progress:
                    progress("Loading the voice model. The first time, this downloads about 5 GB.")
                self._tts = MockTTS() if config.MOCK else VoxTTS()
            return self._tts

    def stt(self, progress=None):
        with self._lock:
            if self._stt is None:
                if self._small_gpu():
                    self._free("_tts", "_mt")
                if progress:
                    progress("Loading the transcription model. The first time, this downloads about 1.6 GB.")
                self._stt = MockSTT() if config.MOCK else WhisperSTT()
            return self._stt

    def mt(self, progress=None):
        with self._lock:
            if self._mt is None:
                if self._small_gpu():
                    self._free("_tts", "_stt")
                if progress:
                    progress("Loading the translation model. The first time, this downloads about 2.5 GB.")
                self._mt = MockMT() if config.MOCK else NLLBTranslator()
            return self._mt


# ===================================================================== speech
class VoxTTS:
    def __init__(self):
        from voxcpm import VoxCPM
        # torch.compile is unreliable on Windows, so it is only enabled elsewhere.
        self.model = VoxCPM.from_pretrained(
            config.TTS_MODEL, load_denoiser=False, optimize=(os.name != "nt"))
        self.sr = int(self.model.tts_model.sample_rate)

    def synth(self, text, reference_wav=None, prompt_wav=None, prompt_text=None,
              style=None, cfg=2.0, steps=10) -> np.ndarray:
        if style:
            text = f"({style.strip().strip('()')}){text}"
        kwargs = dict(text=text, cfg_value=float(cfg), inference_timesteps=int(steps),
                      retry_badcase=True, retry_badcase_max_times=3,
                      retry_badcase_ratio_threshold=6.0)
        if reference_wav:
            kwargs["reference_wav_path"] = str(reference_wav)
        if prompt_wav and prompt_text:
            kwargs["prompt_wav_path"] = str(prompt_wav)
            kwargs["prompt_text"] = prompt_text
        wav = self.model.generate(**kwargs)
        return np.asarray(wav, dtype=np.float32).reshape(-1)


class MockTTS:
    """Makes speech-shaped noise so the app can be tested without a GPU."""
    sr = 48000

    def synth(self, text, reference_wav=None, prompt_wav=None, prompt_text=None,
              style=None, cfg=2.0, steps=10) -> np.ndarray:
        if os.environ.get("TINIG_MOCK_DELAY"):
            import time
            time.sleep(float(os.environ["TINIG_MOCK_DELAY"]))
        seed = abs(hash((text, str(reference_wav), style))) % (2 ** 32)
        rng = np.random.default_rng(seed)
        words = max(1, len(re.findall(r"\w+", text)))
        dur = 0.35 * words + 0.3
        t = np.arange(int(dur * self.sr)) / self.sr
        f0 = 110 + (seed % 120)
        pitch = f0 * (1 + 0.08 * np.sin(2 * np.pi * 0.7 * t))
        phase = 2 * np.pi * np.cumsum(pitch) / self.sr
        voice = sum(np.sin(k * phase) / k for k in range(1, 8))
        syll = 0.5 + 0.5 * np.sin(2 * np.pi * 3.2 * t + rng.uniform(0, 6))
        env = np.clip(syll, 0, 1) ** 1.5
        audio = 0.18 * voice * env + 0.01 * rng.standard_normal(len(t))
        return audio.astype(np.float32)


# ===================================================================== transcription
def _dtype_kw(torch) -> dict:
    """transformers renamed torch_dtype to dtype in 4.56; use whichever this install expects."""
    import transformers
    major, minor = (int(x) for x in transformers.__version__.split(".")[:2])
    key = "dtype" if (major, minor) >= (4, 56) else "torch_dtype"
    return {key: torch.float16 if torch.cuda.is_available() else torch.float32}


class WhisperSTT:
    def __init__(self):
        torch = _torch()
        from transformers import pipeline
        dev = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.pipe = pipeline("automatic-speech-recognition", model=config.STT_MODEL,
                             device=dev, **_dtype_kw(torch))

    def detect_language(self, audio16k: np.ndarray) -> str | None:
        """Guess the spoken language from the loudest 30 seconds (skips silent intros)."""
        torch = _torch()
        win, hop = 30 * 16000, 5 * 16000
        start, best = 0, -1.0
        for s in range(0, max(1, len(audio16k) - win + 1), hop):
            energy = float(np.mean(audio16k[s:s + win] ** 2))
            if energy > best:
                best, start = energy, s
        model = self.pipe.model
        feats = self.pipe.feature_extractor(audio16k[start:start + win], sampling_rate=16000,
                                            return_tensors="pt").input_features
        feats = feats.to(model.device, dtype=model.dtype)
        with torch.inference_mode():
            ids = model.detect_language(feats)
        token = self.pipe.tokenizer.convert_ids_to_tokens(int(ids.reshape(-1)[0]))
        return token.strip("<|>") or None

    def transcribe(self, audio16k: np.ndarray, language: str | None = None) -> dict:
        if not language:
            language = self.detect_language(audio16k)
        gen = {"task": "transcribe"}
        if language:
            gen["language"] = language
        # Without chunk_length_s, Whisper uses its own long-form mode for clips over 30 s,
        # which is more accurate than the pipeline's experimental chunking.
        out = self.pipe({"raw": audio16k, "sampling_rate": 16000}, return_timestamps=True,
                        generate_kwargs=gen)
        total = len(audio16k) / 16000
        segments = []
        for ch in out.get("chunks", []):
            start, end = ch.get("timestamp", (None, None))
            text = (ch.get("text") or "").strip()
            if not text:
                continue
            start = float(start or 0.0)
            end = float(end) if end is not None else min(total, start + 5.0)
            if end <= start:
                end = start + 0.5
            segments.append({"start": round(start, 2), "end": round(end, 2), "text": text})
        return {"text": (out.get("text") or "").strip(), "segments": segments, "language": language}


class MockSTT:
    def transcribe(self, audio16k: np.ndarray, language: str | None = None) -> dict:
        total = len(audio16k) / 16000
        lines = ["This is a test transcript line.", "Tinig Studio is running in test mode.",
                 "Real words appear once the AI models are installed."]
        segments, t, i = [], 0.0, 0
        while t < total - 0.5:
            end = min(total, t + 3.0)
            segments.append({"start": round(t, 2), "end": round(end, 2), "text": lines[i % 3]})
            t, i = end, i + 1
        if not segments:
            segments = [{"start": 0.0, "end": round(max(total, 0.5), 2), "text": lines[0]}]
        return {"text": " ".join(s["text"] for s in segments), "segments": segments,
                "language": language or "en"}


# ===================================================================== translation
class NLLBTranslator:
    def __init__(self):
        torch = _torch()
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        self.torch = torch
        self.device = "cuda:0" if torch.cuda.is_available() else "cpu"
        self.tok = AutoTokenizer.from_pretrained(config.MT_MODEL)
        m = AutoModelForSeq2SeqLM.from_pretrained(config.MT_MODEL, **_dtype_kw(torch))
        self.model = m.to(self.device).eval()

    def translate(self, texts: list[str], src: str, tgt: str) -> list[str]:
        src_code = config.LANG_BY_CODE[src]["nllb"]
        tgt_code = config.LANG_BY_CODE[tgt]["nllb"]
        self.tok.src_lang = src_code
        bos = self.tok.convert_tokens_to_ids(tgt_code)
        results = []
        for i in range(0, len(texts), 8):
            batch = texts[i:i + 8]
            enc = self.tok(batch, return_tensors="pt", padding=True, truncation=True,
                           max_length=400).to(self.device)
            with self.torch.inference_mode():
                out = self.model.generate(**enc, forced_bos_token_id=bos, num_beams=4,
                                          max_new_tokens=400)
            results += self.tok.batch_decode(out, skip_special_tokens=True)
        return [r.strip() for r in results]


class MockMT:
    def translate(self, texts, src, tgt):
        return [f"[{tgt}] {t}" for t in texts]


MODELS = Models()
