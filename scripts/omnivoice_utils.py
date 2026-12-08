#!/usr/bin/env python3
"""Gedeelde OmniVoice-hulpfuncties voor De Schaal van M (Vlaams/Nederlands).

Bevat:
- load_omnivoice_model(): laadt k2-fsa/OmniVoice op CUDA (float16) met
  automatische fallback naar use_kernels=False als een kernel op Windows faalt.
- _normalize_dutch_tts_text(text): zet jaartallen, getallen, procenten,
  kommagetallen, tijden en valuta om naar uitgesproken Vlaams/Nederlands en
  voorkomt afgebroken zinseinden.
"""

from __future__ import annotations

import re
import time

import torch
from omnivoice import OmniVoice

_UNITS = (
    "nul",
    "een",
    "twee",
    "drie",
    "vier",
    "vijf",
    "zes",
    "zeven",
    "acht",
    "negen",
    "tien",
    "elf",
    "twaalf",
    "dertien",
    "veertien",
    "vijftien",
    "zestien",
    "zeventien",
    "achttien",
    "negentien",
)

_TENS = (
    "",
    "",
    "twintig",
    "dertig",
    "veertig",
    "vijftig",
    "zestig",
    "zeventig",
    "tachtig",
    "negentig",
)


def _int_under_100(n: int) -> str:
    if n < 20:
        return _UNITS[n]
    tens, unit = divmod(n, 10)
    if unit == 0:
        return _TENS[tens]
    joiner = "ën" if unit in (2, 3) else "en"
    return f"{_UNITS[unit]}{joiner}{_TENS[tens]}"


def _int_under_1000(n: int) -> str:
    if n < 100:
        return _int_under_100(n)
    hundreds, rem = divmod(n, 100)
    prefix = "honderd" if hundreds == 1 else f"{_UNITS[hundreds]}honderd"
    if rem == 0:
        return prefix
    return f"{prefix}{_int_under_100(rem)}"


def int_to_dutch_words(n: int) -> str:
    """Zet een geheel getal (0 t.e.m. 999999) om naar Nederlandse woorden."""
    if n < 0:
        return f"min {int_to_dutch_words(-n)}"
    if n < 1000:
        return _int_under_1000(n)
    if n >= 1_000_000:
        return str(n)
    thousands, rem = divmod(n, 1000)
    prefix = "duizend" if thousands == 1 else f"{_int_under_1000(thousands)}duizend"
    if rem == 0:
        return prefix
    return f"{prefix} {_int_under_1000(rem)}"


def _year_to_dutch_words(year: int) -> str:
    """Zet jaartallen (1100-1999) om in twee delen zodat ze natuurlijk klinken."""
    century, rest = divmod(year, 100)
    century_word = int_to_dutch_words(century)
    if rest == 0:
        return f"{century_word}honderd"
    return f"{century_word} {_int_under_100(rest)}"


def _decimal_to_dutch_words(int_part: str, frac_part: str) -> str:
    left = int_to_dutch_words(int(int_part))
    # Als het deel na de komma met 0 begint of > 2 cijfers heeft, lees cijfer per cijfer
    if len(frac_part) > 2 or (len(frac_part) > 1 and frac_part.startswith("0")):
        right = " ".join(_UNITS[int(ch)] for ch in frac_part)
    else:
        right = int_to_dutch_words(int(frac_part))
    return f"{left} komma {right}"


def _normalize_dutch_tts_text(text: str) -> str:
    """Schoon tekst op en zet getallen/symbolen om naar uitgesproken Vlaams/Nederlands."""
    if not text:
        return ""

    out = re.sub(r"\s+", " ", text).strip()

    # 1. Valuta (€25, € 25,50, $100)
    def _replace_currency(match: re.Match[str]) -> str:
        symbol = match.group(1)
        whole = int(match.group(2))
        cents = match.group(3)
        unit_name = "euro" if symbol == "€" else "dollar"
        if cents is not None:
            cents_val = int(cents)
            if cents_val == 0:
                return f"{int_to_dutch_words(whole)} {unit_name}"
            return f"{int_to_dutch_words(whole)} {unit_name} {int_to_dutch_words(cents_val)}"
        return f"{int_to_dutch_words(whole)} {unit_name}"

    out = re.sub(r"([€$])\s*(\d{1,6})(?:[,.](\d{1,2}))?\b", _replace_currency, out)

    # 2. Tijden (14:30 -> veertien uur dertig, 09:00 -> negen uur)
    def _replace_time(match: re.Match[str]) -> str:
        hours = int(match.group(1))
        minutes = int(match.group(2))
        if hours > 23 or minutes > 59:
            return match.group(0)
        if minutes == 0:
            return f"{int_to_dutch_words(hours)} uur"
        return f"{int_to_dutch_words(hours)} uur {int_to_dutch_words(minutes)}"

    out = re.sub(r"\b(\d{1,2}):(\d{2})\b", _replace_time, out)

    # 3. Procenten met eventuele decimalen (15% -> vijftien procent, 3,5% -> drie komma vijf procent)
    def _replace_percent(match: re.Match[str]) -> str:
        whole = match.group(1)
        frac = match.group(2)
        if frac is not None:
            return f"{_decimal_to_dutch_words(whole, frac)} procent"
        return f"{int_to_dutch_words(int(whole))} procent"

    out = re.sub(r"\b(\d{1,6})(?:[,.](\d{1,3}))?\s*%", _replace_percent, out)

    # 4. Kommagetallen / decimalen (3,5 of 3.5 -> drie komma vijf)
    out = re.sub(
        r"\b(\d{1,6})[,.](\d{1,3})\b",
        lambda m: _decimal_to_dutch_words(m.group(1), m.group(2)),
        out,
    )

    # 5. Jaartallen (1100-1999) en overige gehele getallen (0-999999)
    def _replace_number(match: re.Match[str]) -> str:
        val = int(match.group(0))
        if 1100 <= val <= 1999:
            return _year_to_dutch_words(val)
        if 0 <= val <= 999_999:
            return int_to_dutch_words(val)
        return match.group(0)

    out = re.sub(r"\b\d{1,6}\b", _replace_number, out)

    # 6. Zinseinde / anti-afkap
    out = re.sub(r"\s+", " ", out).strip()
    if out and out[-1] not in ".!?":
        out += "."
    return out


def load_omnivoice_model(model_id: str = "k2-fsa/OmniVoice") -> OmniVoice:
    """Laad OmniVoice op CUDA (float16) met automatische fallback naar use_kernels=False."""
    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if torch.cuda.is_available() else torch.float32
    print(f"[OmniVoice] Laden van {model_id} op {device} ({dtype})...", flush=True)
    t0 = time.time()
    try:
        model = OmniVoice.from_pretrained(model_id, device_map=device, dtype=dtype)
    except Exception as exc:
        print(
            f"[OmniVoice] Standaard kernel-load mislukt ({exc}); "
            "opnieuw proberen met use_kernels=False...",
            flush=True,
        )
        model = OmniVoice.from_pretrained(
            model_id,
            device_map=device,
            dtype=dtype,
            use_kernels=False,
        )
    print(f"[OmniVoice] Model geladen in {time.time() - t0:.1f}s", flush=True)
    return model
