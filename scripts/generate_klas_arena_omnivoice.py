#!/usr/bin/env python3
"""Render Klas Arena (24 dilemma's: vragen + uitleg) via local OmniVoice (CUDA).

Gebruikt per graad dezelfde Juf/Meester stemmen als de respectievelijke graad-apps:
  - 1e graad: juf=vrouw_03_leda.wav,  meester=man_01_charon.wav
  - 2e graad: juf=vrouw_01_kore.wav,  meester=man_02_fenrir.wav
  - 3e graad: juf=vrouw_02_aoede.wav, meester=man_03_orus.wav

Instellingen:
  - language="nl", postprocess_output=False, fade_duration=0.02, pad_duration=0.20, speed=0.92
"""

import argparse
import json
import re
import shutil
import tempfile
import time
from pathlib import Path

import soundfile as sf
import torch
from omnivoice import OmniVoice

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = PROJECT_ROOT / "klas-arena.html"
MEDIA_SPEECH_DIR = PROJECT_ROOT / "media" / "speech"
SAMPLES_DIR = MEDIA_SPEECH_DIR / "voice_samples"

DEFAULT_REF_TEXT = (
    "Schermen hebben fel blauw licht. Dat maakt je ogen wakker waardoor je hersenen "
    "denken dat het nog nacht is. Zonder schermen slaap je heerlijk en droom je fijn!"
)

GRADE_VOICES = {
    (1, "juf"): SAMPLES_DIR / "vrouw_03_leda.wav",
    (1, "meester"): SAMPLES_DIR / "man_01_charon.wav",
    (2, "juf"): SAMPLES_DIR / "vrouw_01_kore.wav",
    (2, "meester"): SAMPLES_DIR / "man_02_fenrir.wav",
    (3, "juf"): SAMPLES_DIR / "vrouw_02_aoede.wav",
    (3, "meester"): SAMPLES_DIR / "man_03_orus.wav",
}


def load_dilemmas(html_path: Path = HTML_PATH) -> list[dict]:
    txt = html_path.read_text(encoding="utf-8")
    m = re.search(r"const DILEMMAS_DATA\s*=\s*(\[.*?\n\]);", txt, re.S)
    if not m:
        raise ValueError("DILEMMAS_DATA niet gevonden in klas-arena.html")
    return json.loads(m.group(1))


def build_arena_items() -> tuple[list[dict], list[dict]]:
    dilemmas = load_dilemmas()
    questions = []
    feedbacks = []
    for d in dilemmas:
        safe_id = d["id"].replace("-", "_")
        grade_num = int(d["gradeNum"])
        questions.append(
            {
                "id": f"ka_{safe_id}",
                "grade": grade_num,
                "text": (
                    f"{d['title']} {d['scenario']} "
                    f"Optie A: {d['optionA']['text']} "
                    f"Of optie B: {d['optionB']['text']}"
                ),
            }
        )
        feedbacks.append(
            {
                "id": f"ka_fb_{safe_id}",
                "grade": grade_num,
                "text": d["explanation"],
            }
        )
    return questions, feedbacks


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Klas Arena audio met OmniVoice")
    parser.add_argument("--voices", nargs="+", choices=["juf", "meester"], default=["juf", "meester"])
    parser.add_argument("--speed", type=float, default=0.92)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    questions, feedbacks = build_arena_items()
    print(f"Gevonden Klas Arena dilemma's: {len(questions)} vragen + {len(feedbacks)} uitleg", flush=True)
    if args.dry_run:
        for q in questions[:5]:
            print(f"  [G{q['grade']}] {q['id']}: {q['text']}")
        return

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    print(f"[OmniVoice] Laden op {device} ({dtype})...", flush=True)
    t0 = time.time()
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device, dtype=dtype)
    print(f"[OmniVoice] Model geladen in {time.time() - t0:.1f}s", flush=True)

    temp_root = Path(tempfile.mkdtemp(prefix="schaalvanm_ka_"))
    try:
        # Cache voice_clone_prompt per (grade, voice)
        prompts = {}
        for voice_key in args.voices:
            for g in (1, 2, 3):
                ref_path = GRADE_VOICES[(g, voice_key)]
                if not ref_path.exists():
                    raise FileNotFoundError(f"Referentie ontbreekt: {ref_path}")
                prompts[(g, voice_key)] = model.create_voice_clone_prompt(
                    ref_audio=str(ref_path),
                    ref_text=DEFAULT_REF_TEXT,
                    preprocess_prompt=True,
                )

        for voice_key in args.voices:
            t_v = time.time()
            preview_item = {
                "id": "ka_voice_preview",
                "grade": 2,
                "text": (
                    "Hallo! De juf leest de dilemma's en uitleg rustig voor."
                    if voice_key == "juf"
                    else "Hallo! De meester leest de dilemma's en uitleg rustig voor."
                ),
            }
            batches = [
                ("questions", [preview_item, *questions], temp_root / voice_key / "q", MEDIA_SPEECH_DIR / voice_key),
                ("feedback", feedbacks, temp_root / voice_key / "fb", MEDIA_SPEECH_DIR / "feedback" / voice_key),
            ]
            for kind, items, tmp_dir, dest_dir in batches:
                tmp_dir.mkdir(parents=True, exist_ok=True)
                for idx, item in enumerate(items, start=1):
                    t_item = time.time()
                    audios = model.generate(
                        text=item["text"],
                        language="nl",
                        voice_clone_prompt=prompts[(item["grade"], voice_key)],
                        postprocess_output=False,
                        fade_duration=0.02,
                        pad_duration=0.20,
                        speed=args.speed,
                    )
                    wav_data = audios[0]
                    dur = len(wav_data) / model.sampling_rate
                    sf.write(str(tmp_dir / f"{item['id']}.wav"), wav_data, model.sampling_rate, subtype="PCM_16")
                    print(
                        f"  [{voice_key}/{kind}] [{idx:02d}/{len(items):02d}] {item['id']}.wav "
                        f"({dur:.2f}s, {time.time() - t_item:.2f}s)",
                        flush=True,
                    )
                dest_dir.mkdir(parents=True, exist_ok=True)
                for f in tmp_dir.glob("*.wav"):
                    shutil.copy2(f, dest_dir / f.name)
            print(f"=== Klas Arena '{voice_key}' klaar in {time.time() - t_v:.1f}s ===", flush=True)
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


if __name__ == "__main__":
    main()
