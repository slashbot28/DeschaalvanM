#!/usr/bin/env python3
"""Render 1e Graad (1e & 2e leerjaar) antwoord-uitleg (feedback) via local OmniVoice (CUDA).

Gebruikt als referentiestem:
  media/speech/voice_samples/man_01_charon.wav

Instellingen:
  - language="nl"
  - postprocess_output=False
  - fade_duration=0.02
  - pad_duration=0.20
  - speed=0.92

Schrijft eerst naar een tijdelijke map en kopieert daarna naar:
  media/speech/feedback/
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
HTML_PATH = PROJECT_ROOT / "1e-graad.html"
MEDIA_SPEECH_DIR = PROJECT_ROOT / "media" / "speech"
FEEDBACK_DIR = MEDIA_SPEECH_DIR / "feedback"

DEFAULT_REF_TEXT = (
    "Schermen hebben fel blauw licht. Dat maakt je ogen wakker waardoor je hersenen "
    "denken dat het nog nacht is. Zonder schermen slaap je heerlijk en droom je fijn!"
)

VOICE_CONFIGS = {
    "juf": {
        "ref_audio": MEDIA_SPEECH_DIR / "voice_samples" / "vrouw_03_leda.wav",
        "ref_text": DEFAULT_REF_TEXT,
    },
    "meester": {
        "ref_audio": MEDIA_SPEECH_DIR / "voice_samples" / "man_01_charon.wav",
        "ref_text": DEFAULT_REF_TEXT,
    },
}

MISSION_SPECS = [
    ("m1", "m1Questions", "options", "Helemaal juist!", "Oei!"),
    ("m2", "m2Cards", "card", "Knap speurwerk!", "Pas op!"),
    ("m3", "m3Cases", "options", "Super Gamer!", "Dat is niet handig!"),
    ("m4", "m4Cases", "card", "Reclame ontmaskerd!", "Kijk nog eens goed!"),
    ("m5", "m5Cases", "options", "Piep piep! Juist!", "Error! Niet helemaal."),
    ("m6", "m6Cases", "options", "Echte Cyberheld!", "Pas op!"),
    ("m7", "m7Questions", "options", "Uitstekend!", "Probeer nog eens!"),
]


def _extract_js_array(html_text: str, prop_name: str) -> list:
    """Extraheert een JS-array property uit 1e-graad.html en parst die als JSON."""
    m = re.search(rf"\b{re.escape(prop_name)}:\s*(\[)", html_text)
    if not m:
        raise ValueError(f"Array '{prop_name}' niet gevonden in {HTML_PATH}")

    start = m.start(1)
    depth = 0
    in_str = None
    escaped = False
    end = None
    for idx in range(start, len(html_text)):
        ch = html_text[idx]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    end = idx + 1
                    break
    if end is None:
        raise ValueError(f"Einde van array '{prop_name}' niet gevonden")

    js_raw = html_text[start:end]
    # Zet alleen ongequote JS-keys buiten string-literals om naar JSON
    out = []
    i = 0
    n = len(js_raw)
    in_str = None
    escaped = False
    while i < n:
        ch = js_raw[i]
        if in_str:
            if escaped:
                out.append(ch)
                escaped = False
            elif ch == "\\":
                out.append(ch)
                escaped = True
            elif ch == in_str:
                out.append('"')
                in_str = None
            elif in_str == "'" and ch == '"':
                out.append('\\"')
            else:
                out.append(ch)
            i += 1
        else:
            if ch in ('"', "'"):
                in_str = ch
                out.append('"')
                i += 1
            else:
                m_key = re.match(r"([a-zA-Z_][a-zA-Z0-9_]*)\s*:", js_raw[i:])
                if m_key and (i == 0 or js_raw[i - 1] in "{,\n\r\t "):
                    out.append(f'"{m_key.group(1)}":')
                    i += len(m_key.group(0))
                else:
                    out.append(ch)
                    i += 1

    json_str = "".join(out)
    json_str = re.sub(r",\s*([\]}])", r"\1", json_str)
    return json.loads(json_str)


def build_feedback_items(html_path: Path = HTML_PATH) -> list[dict]:
    html_text = html_path.read_text(encoding="utf-8")
    items: list[dict] = []

    for mission_id, prop_name, kind, ok_prefix, err_prefix in MISSION_SPECS:
        arr = _extract_js_array(html_text, prop_name)
        for q_idx, entry in enumerate(arr):
            q_num = q_idx + 1
            if kind == "options":
                for opt_idx, opt in enumerate(entry["options"]):
                    is_correct = bool(opt.get("correct") or opt.get("c"))
                    prefix = ok_prefix if is_correct else err_prefix
                    why = opt["why"].strip()
                    items.append(
                        {
                            "id": f"g1_fb_{mission_id}_q{q_num:02d}_opt{opt_idx + 1}",
                            "mission": mission_id,
                            "q_index": q_idx,
                            "opt_index": opt_idx,
                            "correct": is_correct,
                            "text": f"{prefix} {why}",
                        }
                    )
            else:
                why = entry["why"].strip()
                items.append(
                    {
                        "id": f"g1_fb_{mission_id}_q{q_num:02d}_ok",
                        "mission": mission_id,
                        "q_index": q_idx,
                        "correct": True,
                        "text": f"{ok_prefix} {why}",
                    }
                )
                items.append(
                    {
                        "id": f"g1_fb_{mission_id}_q{q_num:02d}_err",
                        "mission": mission_id,
                        "q_index": q_idx,
                        "correct": False,
                        "text": f"{err_prefix} {why}",
                    }
                )
    return items


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render 1e Graad feedback-uitleg met OmniVoice (juf=vrouw_03_leda.wav, meester=man_01_charon.wav)"
    )
    parser.add_argument("--voices", nargs="+", choices=["juf", "meester"], default=["juf", "meester"], help="Welke stem(men) renderen")
    parser.add_argument("--ref-audio", help="Optioneel: override referentie-WAV (alleen bij 1 stem)")
    parser.add_argument("--ref-text", help="Optioneel: override referentietekst")
    parser.add_argument("--speed", type=float, default=0.92, help="Spreeksnelheid (standaard 0.92)")
    parser.add_argument("--only", nargs="*", help="Optioneel: alleen specifieke IDs renderen")
    parser.add_argument("--dry-run", action="store_true", help="Alleen items tonen zonder te renderen")
    args = parser.parse_args()

    items = build_feedback_items()
    if args.only:
        only_set = set(args.only)
        items = [it for it in items if it["id"] in only_set]

    print(f"Gevonden feedback-fragmenten: {len(items)}", flush=True)
    if args.dry_run:
        for it in items:
            print(f"  {it['id']}: {it['text']}")
        return

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    print(f"[OmniVoice] Laden op {device} ({dtype})...", flush=True)
    t0 = time.time()
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device, dtype=dtype)
    print(f"[OmniVoice] Model geladen in {time.time() - t0:.1f}s", flush=True)

    temp_root = Path(tempfile.mkdtemp(prefix="schaalvanm_g1_fb_"))
    print(f"[Temp] Schrijven naar {temp_root}", flush=True)

    try:
        manifest_voices = {}
        for voice_key in args.voices:
            cfg = VOICE_CONFIGS[voice_key]
            ref_audio_path = Path(args.ref_audio) if (args.ref_audio and len(args.voices) == 1) else cfg["ref_audio"]
            ref_text = args.ref_text if (args.ref_text and len(args.voices) == 1) else cfg["ref_text"]
            if not ref_audio_path.exists():
                raise FileNotFoundError(f"Referentie-audio niet gevonden: {ref_audio_path}")

            print(f"\n=== Feedback stem '{voice_key}' ({ref_audio_path.name}) ===", flush=True)
            voice_prompt = model.create_voice_clone_prompt(
                ref_audio=str(ref_audio_path),
                ref_text=ref_text,
                preprocess_prompt=True,
            )

            tmp_voice_dir = temp_root / voice_key
            tmp_voice_dir.mkdir(parents=True, exist_ok=True)
            rendered_files = []
            t_batch = time.time()

            for idx, item in enumerate(items, start=1):
                item_id = item["id"]
                text = item["text"]
                t_item = time.time()

                audios = model.generate(
                    text=text,
                    language="nl",
                    voice_clone_prompt=voice_prompt,
                    postprocess_output=False,
                    fade_duration=0.02,
                    pad_duration=0.20,
                    speed=args.speed,
                )
                wav_data = audios[0]
                duration_s = len(wav_data) / model.sampling_rate

                out_tmp = tmp_voice_dir / f"{item_id}.wav"
                sf.write(str(out_tmp), wav_data, model.sampling_rate, subtype="PCM_16")

                print(
                    f"  [{idx:02d}/{len(items):02d}] {voice_key}/{item_id}.wav "
                    f"({duration_s:.2f}s audio, klaar in {time.time() - t_item:.2f}s)",
                    flush=True,
                )
                rendered_files.append(
                    {
                        "id": item_id,
                        "file": f"media/speech/feedback/{voice_key}/{item_id}.wav",
                        "duration_s": round(duration_s, 2),
                        "text": text,
                    }
                )

            dest_dir = FEEDBACK_DIR / voice_key
            dest_dir.mkdir(parents=True, exist_ok=True)
            for f in tmp_voice_dir.glob("*.wav"):
                shutil.copy2(f, dest_dir / f.name)

            elapsed = time.time() - t_batch
            print(
                f"=== {len(rendered_files)} bestanden gekopieerd naar {dest_dir} (totaal {elapsed:.1f}s) ===",
                flush=True,
            )
            manifest_voices[voice_key] = rendered_files

        manifest_path = MEDIA_SPEECH_DIR / "g1_feedback_manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(
                {
                    "grade": "1e-graad-feedback",
                    "settings": {
                        "language": "nl",
                        "postprocess_output": False,
                        "fade_duration": 0.02,
                        "pad_duration": 0.20,
                        "speed": args.speed,
                        "sample_rate": model.sampling_rate,
                    },
                    "voices": manifest_voices,
                },
                mf,
                ensure_ascii=False,
                indent=2,
            )
        print(f"\n[Klaar] Manifest opgeslagen in {manifest_path}", flush=True)
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


if __name__ == "__main__":
    main()
