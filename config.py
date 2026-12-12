"""Paths, model names and the language list for Tinig Studio."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
VOICES_DIR = DATA / "voices"
OUTPUTS_DIR = DATA / "outputs"
UPLOADS_DIR = DATA / "uploads"
PREVIEWS_DIR = DATA / "previews"
DUB_DIR = DATA / "dubbing"
WEB_DIR = ROOT / "web"

for _d in (VOICES_DIR, OUTPUTS_DIR, UPLOADS_DIR, PREVIEWS_DIR, DUB_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# Set TINIG_MOCK=1 to run the whole app without AI models (fake audio). Used for testing.
MOCK = os.environ.get("TINIG_MOCK") == "1"

HOST = os.environ.get("TINIG_HOST", "127.0.0.1")
PORT = int(os.environ.get("TINIG_PORT", "7860"))

TTS_MODEL = os.environ.get("TINIG_TTS_MODEL", "openbmb/VoxCPM2")
STT_MODEL = os.environ.get("TINIG_STT_MODEL", "openai/whisper-large-v3-turbo")
MT_MODEL = os.environ.get("TINIG_MT_MODEL", "facebook/nllb-200-distilled-600M")

# The 30 languages VoxCPM2 speaks. code = ISO code (also what Whisper uses), nllb = translation code.
LANGUAGES = [
    {"code": "en", "name": "English", "nllb": "eng_Latn"},
    {"code": "tl", "name": "Tagalog / Filipino", "nllb": "tgl_Latn"},
    {"code": "ar", "name": "Arabic", "nllb": "arb_Arab"},
    {"code": "my", "name": "Burmese", "nllb": "mya_Mymr"},
    {"code": "zh", "name": "Chinese", "nllb": "zho_Hans"},
    {"code": "da", "name": "Danish", "nllb": "dan_Latn"},
    {"code": "nl", "name": "Dutch", "nllb": "nld_Latn"},
    {"code": "fi", "name": "Finnish", "nllb": "fin_Latn"},
    {"code": "fr", "name": "French", "nllb": "fra_Latn"},
    {"code": "de", "name": "German", "nllb": "deu_Latn"},
    {"code": "el", "name": "Greek", "nllb": "ell_Grek"},
    {"code": "he", "name": "Hebrew", "nllb": "heb_Hebr"},
    {"code": "hi", "name": "Hindi", "nllb": "hin_Deva"},
    {"code": "id", "name": "Indonesian", "nllb": "ind_Latn"},
    {"code": "it", "name": "Italian", "nllb": "ita_Latn"},
    {"code": "ja", "name": "Japanese", "nllb": "jpn_Jpan"},
    {"code": "km", "name": "Khmer", "nllb": "khm_Khmr"},
    {"code": "ko", "name": "Korean", "nllb": "kor_Hang"},
    {"code": "lo", "name": "Lao", "nllb": "lao_Laoo"},
    {"code": "ms", "name": "Malay", "nllb": "zsm_Latn"},
    {"code": "no", "name": "Norwegian", "nllb": "nob_Latn"},
    {"code": "pl", "name": "Polish", "nllb": "pol_Latn"},
    {"code": "pt", "name": "Portuguese", "nllb": "por_Latn"},
    {"code": "ru", "name": "Russian", "nllb": "rus_Cyrl"},
    {"code": "es", "name": "Spanish", "nllb": "spa_Latn"},
    {"code": "sw", "name": "Swahili", "nllb": "swh_Latn"},
    {"code": "sv", "name": "Swedish", "nllb": "swe_Latn"},
    {"code": "th", "name": "Thai", "nllb": "tha_Thai"},
    {"code": "tr", "name": "Turkish", "nllb": "tur_Latn"},
    {"code": "vi", "name": "Vietnamese", "nllb": "vie_Latn"},
]
LANG_BY_CODE = {l["code"]: l for l in LANGUAGES}
# Whisper reports languages by English name; map them back to codes.
LANG_BY_WHISPER_NAME = {
    "english": "en", "tagalog": "tl", "arabic": "ar", "burmese": "my", "myanmar": "my",
    "chinese": "zh", "danish": "da", "dutch": "nl", "finnish": "fi", "french": "fr",
    "german": "de", "greek": "el", "hebrew": "he", "hindi": "hi", "indonesian": "id",
    "italian": "it", "japanese": "ja", "khmer": "km", "korean": "ko", "lao": "lo",
    "malay": "ms", "norwegian": "no", "polish": "pl", "portuguese": "pt", "russian": "ru",
    "spanish": "es", "castilian": "es", "swahili": "sw", "swedish": "sv", "thai": "th",
    "turkish": "tr", "vietnamese": "vi",
}

# Quality presets map to VoxCPM2 diffusion steps.
QUALITY_STEPS = {"fast": 6, "balanced": 10, "best": 20}


def whisper_language_name(code: str | None) -> str | None:
    """Full English name for any language Whisper can detect, e.g. 'ro' -> 'Romanian'."""
    if not code:
        return None
    if code in LANG_BY_CODE:
        return LANG_BY_CODE[code]["name"]
    try:
        from transformers.models.whisper.tokenization_whisper import LANGUAGES
        return LANGUAGES.get(code, code).title()
    except Exception:
        return code
