#!/usr/bin/env python3
"""Generate 3 Flemish male and 3 Flemish female voice samples via Google Gemini TTS.

Saves 24 kHz 16-bit mono WAV files in `media/speech/voice_samples/` so they can
be used later as reference voices for OmniVoice cloning.

Usage:
    $env:GEMINI_API_KEY = "YOUR_API_KEY"
    python scripts/generate_google_tts_voices.py
"""

import argparse
import os
import time
import wave
from pathlib import Path

from google import genai
from google.genai import errors, types

DEFAULT_MODEL = "gemini-2.5-flash-preview-tts"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = PROJECT_ROOT / "media" / "speech" / "voice_samples"

DEFAULT_TEXT = (
    "Schermen hebben fel blauw licht. Dat maakt je ogen wakker waardoor je hersenen "
    "denken dat het nog nacht is. Zonder schermen slaap je heerlijk en droom je fijn!"
)

VOICES = [
    ("man_01_charon.wav", "Charon", "man", "warme, rustige meesterstem"),
    ("man_02_fenrir.wav", "Fenrir", "man", "vriendelijke, energieke meesterstem"),
    ("man_03_orus.wav", "Orus", "man", "duidelijke, kalme vertelstem"),
    ("vrouw_01_kore.wav", "Kore", "vrouw", "zachte, warme jufstem"),
    ("vrouw_02_aoede.wav", "Aoede", "vrouw", "vrolijke, heldere jufstem"),
    ("vrouw_03_leda.wav", "Leda", "vrouw", "rustige, natuurlijke vertelstem"),
]


def generate_flemish_wav(
    client: genai.Client,
    text: str,
    out_path: Path,
    model: str,
    voice_name: str,
    gender_label: str,
    style_hint: str,
) -> None:
    """Synthesize natural Flemish speech and save as 24 kHz 16-bit mono WAV."""
    prompt = (
        f"Spreek deze tekst duidelijk, warm en natuurlijk uit als een Vlaamse {gender_label} "
        f"({style_hint}) met een natuurlijk Vlaams accent (België): {text}"
    )

    response = None
    for attempt in range(1, 5):
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                voice_name=voice_name,
                            )
                        )
                    ),
                ),
            )
            break
        except errors.ClientError as exc:
            if exc.code == 429 and attempt < 4:
                wait_s = 25
                print(f"  Rate limit (429), wacht {wait_s}s en probeer opnieuw...", flush=True)
                time.sleep(wait_s)
            else:
                raise

    audio_bytes = None
    for candidate in (response.candidates or []):
        for part in candidate.content.parts or []:
            if part.inline_data and part.inline_data.data:
                audio_bytes = part.inline_data.data
                break
        if audio_bytes:
            break

    if not audio_bytes:
        raise RuntimeError(f"Geen audio ontvangen van {model} voor stem {voice_name}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)       # Mono
        wf.setsampwidth(2)       # 16-bit PCM
        wf.setframerate(24000)   # 24 kHz
        wf.writeframes(audio_bytes)


def main() -> None:
    parser = argparse.ArgumentParser(description="Genereer 3 Vlaamse mannen- en 3 vrouwenstemmen via Google Gemini TTS")
    parser.add_argument("--text", default=DEFAULT_TEXT, help="Tekst om in te spreken")
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR), help="Doelmap voor de .wav bestanden")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Gemini TTS model")
    parser.add_argument("--delay", type=float, default=22.0, help="Wachttijd in seconden tussen requests (Free Tier RPM)")
    args = parser.parse_args()

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        raise SystemExit(
            "GEMINI_API_KEY ontbreekt in je environment.\n"
            "Stel deze eerst in met:\n"
            '  $env:GEMINI_API_KEY = "JOUW_API_KEY"'
        )

    client = genai.Client(api_key=api_key, http_options=types.HttpOptions(api_version="v1beta"))
    out_dir = Path(args.out_dir)

    for idx, (filename, voice_name, gender_label, style_hint) in enumerate(VOICES, start=1):
        out_path = out_dir / filename
        print(f"[{idx}/{len(VOICES)}] ({gender_label}: {voice_name}) -> {out_path} ...", flush=True)
        generate_flemish_wav(
            client=client,
            text=args.text,
            out_path=out_path,
            model=args.model,
            voice_name=voice_name,
            gender_label=gender_label,
            style_hint=style_hint,
        )
        if idx < len(VOICES) and args.delay > 0:
            time.sleep(args.delay)

    print(f"\nKlaar! Alle {len(VOICES)} Vlaamse stemvoorbeelden staan in {out_dir}", flush=True)


if __name__ == "__main__":
    main()
