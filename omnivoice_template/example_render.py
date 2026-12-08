#!/usr/bin/env python3
"""Minimalistisch starttemplate om Vlaamse/Nederlandse audio te genereren met OmniVoice.

Kopieer `omnivoice_utils.py` en dit script naar je nieuwe project, pas `REF_AUDIO`,
`REF_TEXT` en `ITEMS` aan, en voer het uit met de CUDA Python-omgeving.
"""

from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

import soundfile as sf
from omnivoice_utils import _normalize_dutch_tts_text, load_omnivoice_model

PROJECT_ROOT = Path(__file__).resolve().parent
OUT_DIR = PROJECT_ROOT / "media" / "speech"

# Pas dit aan naar jouw referentiestem (.wav) en exacte transcriptie
REF_AUDIO = PROJECT_ROOT / "media" / "speech" / "voice_samples" / "vrouw_01_kore.wav"
REF_TEXT = (
    "Schermen hebben fel blauw licht. Dat maakt je ogen wakker waardoor je hersenen "
    "denken dat het nog nacht is. Zonder schermen slaap je heerlijk en droom je fijn!"
)

# Voorbeelditems in vlot Vlaams
ITEMS = [
    {"id": "intro", "text": "Welkom! In 2016 startte dit project om 14:30 met 15% korting"},
    {"id": "vraag_01", "text": "Hoeveel kost een ticket van €25 met 3,5% extra korting"},
]


def main() -> None:
    if not REF_AUDIO.exists():
        raise FileNotFoundError(f"Referentie-audio niet gevonden: {REF_AUDIO}")

    model = load_omnivoice_model()
    voice_prompt = model.create_voice_clone_prompt(
        ref_audio=str(REF_AUDIO),
        ref_text=REF_TEXT,
        preprocess_prompt=True,
    )

    temp_dir = Path(tempfile.mkdtemp(prefix="omnivoice_tpl_"))
    try:
        for idx, item in enumerate(ITEMS, start=1):
            t0 = time.time()
            clean_text = _normalize_dutch_tts_text(item["text"])
            audios = model.generate(
                text=clean_text,
                language="nl",
                voice_clone_prompt=voice_prompt,
                postprocess_output=False,
                fade_duration=0.02,
                pad_duration=0.20,
                speed=0.92,
            )
            out_tmp = temp_dir / f"{item['id']}.wav"
            sf.write(str(out_tmp), audios[0], model.sampling_rate, subtype="PCM_16")
            print(f"[{idx:02d}/{len(ITEMS):02d}] {item['id']}.wav ({time.time() - t0:.2f}s)")

        OUT_DIR.mkdir(parents=True, exist_ok=True)
        for wav_file in temp_dir.glob("*.wav"):
            shutil.copy2(wav_file, OUT_DIR / wav_file.name)
        print(f"Klaar! Bestanden gekopieerd naar: {OUT_DIR}")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
