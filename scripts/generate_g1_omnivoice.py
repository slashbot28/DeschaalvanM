#!/usr/bin/env python3
"""Render 1e Graad (1e & 2e leerjaar) mediawijsheid questions via local OmniVoice (CUDA).

Uses:
  - postprocess_output=False  (no automatic trailing silence trimming)
  - fade_duration=0.02        (short 20 ms fade-in/out)
  - pad_duration=0.20         (200 ms calm silence before and after speech)
  - speed=0.92                (calm speaking pace so the last word is fully pronounced)

Writes all .wav files to a temporary directory first, then copies them atomically to:
  media/speech/juf/
  media/speech/meester/
"""

import argparse
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

import soundfile as sf
import torch
from omnivoice import OmniVoice

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MEDIA_SPEECH_DIR = PROJECT_ROOT / "media" / "speech"

REF_TEXT_SHARED = (
    "Hoe noemt men een aanval waarbij criminelen via een valse e-mail of website "
    "proberen wachtwoorden te stelen?"
)

VOICE_CONFIGS = {
    "juf": {
        "label": "Juf (Vlaamse vrouwenstem - q46_phishing.wav)",
        "ref_audio": Path(
            r"C:\Users\Geert\Downloads\BuzzPrepare-windows-x64\BuzzPrepare\_vragen buzz\media\speech\q46_phishing.wav"
        ),
        "ref_text": REF_TEXT_SHARED,
        "preview_text": "Hallo! De juf leest de vragen rustig voor.",
    },
    "meester": {
        "label": "Meester (Vlaamse mannenstem - meester_ref.wav)",
        "ref_audio": PROJECT_ROOT / "scripts" / "refs" / "meester_ref.wav",
        "ref_text": REF_TEXT_SHARED,
        "preview_text": "Hallo! De meester leest de vragen rustig voor.",
    },
}

# 1e Graad (1e & 2e leerjaar) - Alle vragen + intro
G1_ITEMS = [
    {
        "id": "g1_intro",
        "mission": "home",
        "text": (
            "Welkom bij De Schaal van M voor het eerste en tweede leerjaar! "
            "Klik op een eilandje of doosje om een spelletje te starten."
        ),
    },
    # Missie 1: Schermtijd & Balans (3 vragen)
    {
        "id": "g1_m1_q01",
        "mission": "m1",
        "index": 0,
        "text": (
            "Het is bed tijd en je ligt in je bed. Mag de tablet mee onder het deken? "
            "Je wil eigenlijk nog heel graag een filmpje kijken."
        ),
    },
    {
        "id": "g1_m1_q02",
        "mission": "m1",
        "index": 1,
        "text": (
            "Het is zonnig buiten en je zit al één uur naar een scherm te kijken. Wat is nu slim? "
            "Je vriendjes spelen buiten tikkertje op het gras."
        ),
    },
    {
        "id": "g1_m1_q03",
        "mission": "m1",
        "index": 2,
        "text": (
            "Papa of mama roept: Aan tafel, we gaan samen eten! Wat doe je met de gsm of tablet? "
            "Het eten ruikt al heel lekker."
        ),
    },
    # Missie 2: Geheimen & Privacy (4 kaarten)
    {
        "id": "g1_m2_q01",
        "mission": "m2",
        "index": 0,
        "text": (
            "De bankkaart of pincode van mama of papa. "
            "Iemand in een gratis spelletje zegt: Typ hier de geheime code voor gratis munten! "
            "Is dit geheim, of mag iedereen dit weten?"
        ),
    },
    {
        "id": "g1_m2_q02",
        "mission": "m2",
        "index": 1,
        "text": (
            "Je lievelingseten, pizza met kaas! "
            "Iemand vraagt in een quiz: Wat eet jij het allerliefste op zaterdag? "
            "Is dit geheim, of mag iedereen dit weten?"
        ),
    },
    {
        "id": "g1_m2_q03",
        "mission": "m2",
        "index": 2,
        "text": (
            "Je straatnaam en huisnummer. "
            "Een onbekende in een spel vraagt: Waar woon jij precies? Ik wil langskomen! "
            "Is dit geheim, of mag iedereen dit weten?"
        ),
    },
    {
        "id": "g1_m2_q04",
        "mission": "m2",
        "index": 3,
        "text": (
            "Jouw geheime wachtwoord. "
            "Een klasgenootje vraagt: Mag ik jouw wachtwoord zodat ik jouw poppetje kan zien? "
            "Is dit geheim, of mag iedereen dit weten?"
        ),
    },
    # Missie 3: Gamen & Eerlijk Spelen (3 situaties)
    {
        "id": "g1_m3_q01",
        "mission": "m3",
        "index": 0,
        "text": (
            "Je verliest een spelletje! "
            "Je verliest een potje Mario of Roblox en je bent heel erg boos. "
            "Wat doe je?"
        ),
    },
    {
        "id": "g1_m3_q02",
        "mission": "m3",
        "index": 1,
        "text": (
            "Een knipperende knop: Koop duizend diamanten voor negen euro negenennegentig! "
            "Je poppetje kan dan een gouden hoedje krijgen. "
            "Wat doe je?"
        ),
    },
    {
        "id": "g1_m3_q03",
        "mission": "m3",
        "index": 2,
        "text": (
            "Samen spelen met een vriendje in de klas. "
            "Er is maar één tablet en jullie willen allebei spelen. "
            "Wat doe je?"
        ),
    },
    # Missie 4: Reclame Speurneus (3 berichten)
    {
        "id": "g1_m4_q01",
        "mission": "m4",
        "index": 0,
        "text": (
            "Filmpje: Dit is het allerbeste waterpistool! Koop hem nu bij de winkel! "
            "Er klinkt drukke muziek en grote letters roepen dat je hem moet kopen. "
            "Is dit reclame om speelgoed te verkopen, of gewoon een filmpje?"
        ),
    },
    {
        "id": "g1_m4_q02",
        "mission": "m4",
        "index": 1,
        "text": (
            "Ketnet Zomeravontuur: Een verhaaltje over eendjes in de vijver. "
            "Een vrolijke tekenfilm over twee eendjes die leren zwemmen. Niemand vraagt geld. "
            "Is dit reclame om speelgoed te verkopen, of gewoon een filmpje?"
        ),
    },
    {
        "id": "g1_m4_q03",
        "mission": "m4",
        "index": 2,
        "text": (
            "Een vlogger zegt: Mmm, deze snoepjes zijn de allerlekkerste ter wereld! "
            "In de hoek van het scherm staat in kleine lettertjes hashtag advertentie of gesponsord. "
            "Is dit reclame om speelgoed te verkopen, of gewoon een filmpje?"
        ),
    },
    # Missie 5: Robots & Computers (3 vragen)
    {
        "id": "g1_m5_q01",
        "mission": "m5",
        "index": 0,
        "text": (
            "Kan een speelgoedrobot verliefd worden of echt verdrietig zijn? "
            "Hij maakt soms wel lieve piepgeluidjes en lacht met lichtjes."
        ),
    },
    {
        "id": "g1_m5_q02",
        "mission": "m5",
        "index": 1,
        "text": (
            "Als een stofzuigrobot tegen een stoelpoot botst, wat doet hij dan? "
            "Denkt hij na, of volgt hij een regeltje?"
        ),
    },
    {
        "id": "g1_m5_q03",
        "mission": "m5",
        "index": 2,
        "text": (
            "Wie bedenkt eigenlijk wat een tablet of computer moet doen? "
            "Waar komen al die leuke spelletjes vandaan?"
        ),
    },
    # Missie 6: Lief Zijn Online & Praten (3 situaties)
    {
        "id": "g1_m6_q01",
        "mission": "m6",
        "index": 0,
        "text": (
            "Iemand stuurt in een berichtje: Jij mag niet meedoen, jij bent stom! "
            "Hoe reageer je als een echte cyberheld?"
        ),
    },
    {
        "id": "g1_m6_q02",
        "mission": "m6",
        "index": 1,
        "text": (
            "Je klasgenootje valt per ongeluk in een modderplas en jij hebt een foto gemaakt. "
            "Mag je die zomaar online zetten? Het ziet er wel heel grappig uit."
        ),
    },
    {
        "id": "g1_m6_q03",
        "mission": "m6",
        "index": 2,
        "text": (
            "Je klikt per ongeluk op een filmpje en je ziet iets engs waar je van schrikt. "
            "Je hart klopt heel snel en je voelt je bang. Wat is de beste reactie?"
        ),
    },
    # Missie 7: Kritikat's Finale Quiz (4 vragen)
    {
        "id": "g1_m7_q01",
        "mission": "m7",
        "index": 0,
        "text": "Finale vraag één: Wat is de beste regel voor een schermpauze?",
    },
    {
        "id": "g1_m7_q02",
        "mission": "m7",
        "index": 1,
        "text": "Finale vraag twee: Mag je aan een vreemde op internet vertellen waar je school is?",
    },
    {
        "id": "g1_m7_q03",
        "mission": "m7",
        "index": 2,
        "text": "Finale vraag drie: Waarom maken mensen reclame in filmpjes?",
    },
    {
        "id": "g1_m7_q04",
        "mission": "m7",
        "index": 3,
        "text": "Finale vraag vier: Wat doe je als je iets engs of gemeens ziet op je scherm?",
    },
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 1e Graad vragen met OmniVoice")
    parser.add_argument(
        "--voices",
        nargs="+",
        default=["juf", "meester"],
        choices=["juf", "meester"],
        help="Welke stemmen genereren (standaard: juf en meester)",
    )
    parser.add_argument(
        "--ref-audio",
        type=str,
        default=None,
        help="Optioneel pad naar een aangepast referentie-.wav bestand (als je 1 stem kiest)",
    )
    parser.add_argument(
        "--ref-text",
        type=str,
        default=None,
        help="Optionele referentietekst bij --ref-audio",
    )
    parser.add_argument(
        "--only",
        nargs="*",
        default=None,
        help="Alleen specifieke item-IDs renderen (bv. g1_m1_q01)",
    )
    parser.add_argument("--speed", type=float, default=0.92, help="Spreeksnelheid (default 0.92)")
    args = parser.parse_args()

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device.startswith("cuda") else torch.float32
    print(f"[OmniVoice] Laden van model k2-fsa/OmniVoice op {device} ({dtype})...", flush=True)
    t0 = time.time()
    model = OmniVoice.from_pretrained(
        "k2-fsa/OmniVoice",
        device_map=device,
        dtype=dtype,
    )
    print(f"[OmniVoice] Model geladen in {time.time() - t0:.1f}s (sample rate: {model.sampling_rate} Hz)", flush=True)

    # kopieer juf referentie ook lokaal naar scripts/refs/juf_ref.wav voor reproduceerbaarheid
    refs_dir = PROJECT_ROOT / "scripts" / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    juf_src = VOICE_CONFIGS["juf"]["ref_audio"]
    juf_local = refs_dir / "juf_ref.wav"
    if juf_src.exists() and not juf_local.exists():
        shutil.copy2(juf_src, juf_local)

    temp_root = Path(tempfile.mkdtemp(prefix="schaalvanm_omnivoice_"))
    print(f"[OmniVoice] Tijdelijke werkmap: {temp_root}", flush=True)

    manifest_summary = {}

    try:
        for voice_key in args.voices:
            cfg = VOICE_CONFIGS[voice_key]
            ref_audio_path = Path(args.ref_audio) if (args.ref_audio and len(args.voices) == 1) else cfg["ref_audio"]
            if not ref_audio_path.exists() and voice_key == "juf" and juf_local.exists():
                ref_audio_path = juf_local
            if not ref_audio_path.exists():
                raise FileNotFoundError(f"Referentie-audio niet gevonden voor '{voice_key}': {ref_audio_path}")

            ref_text = args.ref_text if (args.ref_text and len(args.voices) == 1) else cfg["ref_text"]

            print(f"\n=== Stem: {voice_key.upper()} ({cfg['label']}) ===", flush=True)
            print(f"    Referentie: {ref_audio_path}", flush=True)

            voice_prompt = model.create_voice_clone_prompt(
                ref_audio=str(ref_audio_path),
                ref_text=ref_text,
                preprocess_prompt=True,
            )

            items_for_voice = [
                {
                    "id": "g1_voice_preview",
                    "mission": "preview",
                    "text": cfg["preview_text"],
                },
                *G1_ITEMS,
            ]
            if args.only:
                only_set = set(args.only)
                items_for_voice = [it for it in items_for_voice if it["id"] in only_set]

            tmp_voice_dir = temp_root / voice_key
            tmp_voice_dir.mkdir(parents=True, exist_ok=True)

            voice_start = time.time()
            rendered_files = []

            for idx, item in enumerate(items_for_voice, start=1):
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
                    f"  [{idx:02d}/{len(items_for_voice):02d}] {voice_key}/{item_id}.wav "
                    f"({duration_s:.2f}s audio, klaar in {time.time() - t_item:.2f}s)",
                    flush=True,
                )
                rendered_files.append(
                    {
                        "id": item_id,
                        "file": f"media/speech/{voice_key}/{item_id}.wav",
                        "duration_s": round(duration_s, 2),
                        "text": text,
                    }
                )

            # Kopieer vanuit tijdelijke map naar media/speech/<voice_key>/
            dest_voice_dir = MEDIA_SPEECH_DIR / voice_key
            dest_voice_dir.mkdir(parents=True, exist_ok=True)
            for f in tmp_voice_dir.glob("*.wav"):
                shutil.copy2(f, dest_voice_dir / f.name)

            elapsed = time.time() - voice_start
            print(
                f"=== {len(rendered_files)} bestanden voor '{voice_key}' gekopieerd naar {dest_voice_dir} "
                f"(totaal {elapsed:.1f}s) ===",
                flush=True,
            )
            manifest_summary[voice_key] = rendered_files

        # Schrijf manifest.json weg
        MEDIA_SPEECH_DIR.mkdir(parents=True, exist_ok=True)
        manifest_path = MEDIA_SPEECH_DIR / "g1_manifest.json"
        with open(manifest_path, "w", encoding="utf-8") as mf:
            json.dump(
                {
                    "grade": "1e-graad",
                    "settings": {
                        "postprocess_output": False,
                        "fade_duration": 0.02,
                        "pad_duration": 0.20,
                        "speed": args.speed,
                        "sample_rate": model.sampling_rate,
                    },
                    "voices": manifest_summary,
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
