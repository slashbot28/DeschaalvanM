#!/usr/bin/env python3
"""Render 2e Graad (3e & 4e leerjaar) vragen + antwoord-uitleg via local OmniVoice (CUDA).

Gebruikt voor 'juf':
  media/speech/voice_samples/vrouw_01_kore.wav

Instellingen:
  - language="nl"
  - postprocess_output=False
  - fade_duration=0.02
  - pad_duration=0.20
  - speed=0.92

Schrijft eerst naar een tijdelijke map en kopieert daarna naar:
  media/speech/juf/          (vragen & intro: g2_*)
  media/speech/feedback/juf/ (antwoord-uitleg: g2_fb_*)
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
HTML_PATH = PROJECT_ROOT / "2e-graad.html"
MEDIA_SPEECH_DIR = PROJECT_ROOT / "media" / "speech"

DEFAULT_REF_TEXT = (
    "Schermen hebben fel blauw licht. Dat maakt je ogen wakker waardoor je hersenen "
    "denken dat het nog nacht is. Zonder schermen slaap je heerlijk en droom je fijn!"
)

VOICE_CONFIGS = {
    "juf": {
        "ref_audio": MEDIA_SPEECH_DIR / "voice_samples" / "vrouw_01_kore.wav",
        "ref_text": DEFAULT_REF_TEXT,
        "preview_text": "Hallo! De juf leest de vragen en uitleg rustig voor.",
    },
    "meester": {
        "ref_audio": MEDIA_SPEECH_DIR / "voice_samples" / "man_02_fenrir.wav",
        "ref_text": DEFAULT_REF_TEXT,
        "preview_text": "Hallo! De meester leest de vragen en uitleg rustig voor.",
    },
}


def _extract_js_array(html_text: str, prop_name: str) -> list:
    """Extraheert een JS-array property uit 2e-graad.html en parst die als JSON."""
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


def build_g2_items(html_path: Path = HTML_PATH) -> tuple[list[dict], list[dict]]:
    html_text = html_path.read_text(encoding="utf-8")
    questions: list[dict] = [
        {
            "id": "g2_intro",
            "mission": "home",
            "text": "Welkom bij De Schaal van M voor de tweede graad! Kies een missie om te starten.",
        },
        {
            "id": "g2_m1_q01",
            "mission": "m1",
            "text": (
                "Bouw een supersterk wachtwoord in de kluis! Zorg dat het lang genoeg is "
                "en hoofdletters, cijfers en een speciaal teken heeft."
            ),
        },
    ]
    feedbacks: list[dict] = [
        {
            "id": "g2_fb_m1_ok",
            "mission": "m1",
            "text": "Schitterend! Een hacker zou hier meer dan 200 jaar over doen!",
        },
        {
            "id": "g2_fb_m1_err",
            "mission": "m1",
            "text": "Kijk naar de grijze bolletjes en voeg ontbrekende ingrediënten toe.",
        },
    ]

    # Missie 2: Privacy Speurneus
    for idx, card in enumerate(_extract_js_array(html_text, "m2Cards")):
        q_num = idx + 1
        questions.append(
            {
                "id": f"g2_m2_q{q_num:02d}",
                "mission": "m2",
                "text": f"{card['title']}. {card['desc']} Mag je dit delen of hou je dit privé?",
            }
        )
        feedbacks.append(
            {
                "id": f"g2_fb_m2_q{q_num:02d}_ok",
                "mission": "m2",
                "text": f"{card['feedback']} {card['why']}",
            }
        )
        feedbacks.append(
            {
                "id": f"g2_fb_m2_q{q_num:02d}_err",
                "mission": "m2",
                "text": f"Pas op: {card['feedback']} {card['why']}",
            }
        )

    # Missie 3: Cyberheld Chat
    for idx, sc in enumerate(_extract_js_array(html_text, "m3Scenarios")):
        q_num = idx + 1
        questions.append(
            {
                "id": f"g2_m3_q{q_num:02d}",
                "mission": "m3",
                "text": f"{sc['title']}. {sc['prompt']}",
            }
        )
        for opt_idx, choice in enumerate(sc["choices"]):
            feedbacks.append(
                {
                    "id": f"g2_fb_m3_q{q_num:02d}_opt{opt_idx + 1}",
                    "mission": "m3",
                    "text": f"{choice['feedback']} {choice['why']}",
                }
            )

    # Missie 4: Reclame Detective
    for idx, item in enumerate(_extract_js_array(html_text, "m4Cases")):
        q_num = idx + 1
        questions.append(
            {
                "id": f"g2_m4_q{q_num:02d}",
                "mission": "m4",
                "text": f"{item['channel']} door {item['creator']}. {item['content']} Is dit reclame of geen reclame?",
            }
        )
        feedbacks.append(
            {
                "id": f"g2_fb_m4_q{q_num:02d}_ok",
                "mission": "m4",
                "text": f"Goed gezien! {item['why']}",
            }
        )
        feedbacks.append(
            {
                "id": f"g2_fb_m4_q{q_num:02d}_err",
                "mission": "m4",
                "text": f"Pas op, even speuren: {item['why']}",
            }
        )

    # Missie 6: Cookie & Klik Monster
    for idx, stage in enumerate(_extract_js_array(html_text, "m6Stages")):
        q_num = idx + 1
        questions.append(
            {
                "id": f"g2_m6_q{q_num:02d}",
                "mission": "m6",
                "text": f"{stage['title']}. {stage['desc']}",
            }
        )
        for opt_idx, btn in enumerate(stage["buttons"]):
            text = btn["fb"] if btn.get("safe") else f"{btn['fb']} Probeer de andere knop!"
            feedbacks.append(
                {
                    "id": f"g2_fb_m6_q{q_num:02d}_opt{opt_idx + 1}",
                    "mission": "m6",
                    "text": text,
                }
            )

    # Missie 7: Zoekrobot & Factcheck
    for idx, stage in enumerate(_extract_js_array(html_text, "m7Stages")):
        q_num = idx + 1
        questions.append(
            {
                "id": f"g2_m7_q{q_num:02d}",
                "mission": "m7",
                "text": stage["task"],
            }
        )
        for opt_idx, opt in enumerate(stage["options"]):
            feedbacks.append(
                {
                    "id": f"g2_fb_m7_q{q_num:02d}_opt{opt_idx + 1}",
                    "mission": "m7",
                    "text": opt["fb"],
                }
            )

    # Missie 8: Boss Finale Master Quiz
    for idx, item in enumerate(_extract_js_array(html_text, "m8Questions")):
        q_num = idx + 1
        questions.append(
            {
                "id": f"g2_m8_q{q_num:02d}",
                "mission": "m8",
                "text": item["q"],
            }
        )
        feedbacks.append(
            {
                "id": f"g2_fb_m8_q{q_num:02d}_ok",
                "mission": "m8",
                "text": f"Raak! Dat is het juiste antwoord! {item['whyCorrect']}",
            }
        )
    feedbacks.append(
        {
            "id": "g2_fb_m8_err",
            "mission": "m8",
            "text": "De Trol weerstaat je aanval! Denk logisch na en kies opnieuw!",
        }
    )

    return questions, feedbacks


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render 2e Graad vragen en antwoord-uitleg met OmniVoice"
    )
    parser.add_argument("--voices", nargs="+", choices=["juf", "meester"], default=["juf", "meester"])
    parser.add_argument("--speed", type=float, default=0.92)
    parser.add_argument("--only", nargs="*", help="Optioneel: alleen specifieke IDs renderen")
    parser.add_argument("--dry-run", action="store_true", help="Alleen items tonen zonder te renderen")
    args = parser.parse_args()

    questions, feedbacks = build_g2_items()
    print(f"Gevonden 2e graad vragen: {len(questions)} | feedback-fragmenten: {len(feedbacks)}", flush=True)

    if args.dry_run:
        print("\n--- VRAGEN ---")
        for q in questions:
            print(f"  {q['id']}: {q['text']}")
        print("\n--- FEEDBACK ---")
        for f in feedbacks:
            print(f"  {f['id']}: {f['text']}")
        return

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    print(f"[OmniVoice] Laden op {device} ({dtype})...", flush=True)
    t0 = time.time()
    model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=device, dtype=dtype)
    print(f"[OmniVoice] Model geladen in {time.time() - t0:.1f}s", flush=True)

    temp_root = Path(tempfile.mkdtemp(prefix="schaalvanm_g2_"))
    print(f"[Temp] Schrijven naar {temp_root}", flush=True)

    try:
        manifest_voices = {}
        for voice_key in args.voices:
            cfg = VOICE_CONFIGS[voice_key]
            ref_audio_path = cfg["ref_audio"]
            if not ref_audio_path.exists():
                raise FileNotFoundError(f"Referentie-audio niet gevonden: {ref_audio_path}")

            print(f"\n=== 2e Graad stem '{voice_key}' ({ref_audio_path.name}) ===", flush=True)
            voice_prompt = model.create_voice_clone_prompt(
                ref_audio=str(ref_audio_path),
                ref_text=cfg["ref_text"],
                preprocess_prompt=True,
            )

            q_items = [
                {"id": "g2_voice_preview", "mission": "preview", "text": cfg["preview_text"]},
                *questions,
            ]
            fb_items = list(feedbacks)
            if args.only:
                only_set = set(args.only)
                q_items = [it for it in q_items if it["id"] in only_set]
                fb_items = [it for it in fb_items if it["id"] in only_set]

            all_batches = [
                ("questions", q_items, temp_root / voice_key / "q", MEDIA_SPEECH_DIR / voice_key),
                ("feedback", fb_items, temp_root / voice_key / "fb", MEDIA_SPEECH_DIR / "feedback" / voice_key),
            ]

            voice_manifest = {"questions": [], "feedback": []}
            t_voice = time.time()

            for kind, batch_items, tmp_dir, dest_dir in all_batches:
                tmp_dir.mkdir(parents=True, exist_ok=True)
                for idx, item in enumerate(batch_items, start=1):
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

                    out_tmp = tmp_dir / f"{item_id}.wav"
                    sf.write(str(out_tmp), wav_data, model.sampling_rate, subtype="PCM_16")

                    print(
                        f"  [{kind}] [{idx:02d}/{len(batch_items):02d}] {item_id}.wav "
                        f"({duration_s:.2f}s audio, klaar in {time.time() - t_item:.2f}s)",
                        flush=True,
                    )
                    voice_manifest[kind].append(
                        {
                            "id": item_id,
                            "duration_s": round(duration_s, 2),
                            "text": text,
                        }
                    )

                dest_dir.mkdir(parents=True, exist_ok=True)
                for f in tmp_dir.glob("*.wav"):
                    shutil.copy2(f, dest_dir / f.name)

            print(
                f"=== Klaar voor '{voice_key}': {len(q_items)} vragen + {len(fb_items)} feedback "
                f"(totaal {time.time() - t_voice:.1f}s) ===",
                flush=True,
            )
            manifest_voices[voice_key] = voice_manifest

        manifest_path = MEDIA_SPEECH_DIR / "g2_manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(
                {
                    "grade": "2e-graad",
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
