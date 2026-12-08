# OmniVoice Vlaams/Nederlands Template

Deze map bevat alle kant-en-klare OmniVoice-scripts om meteen in een nieuw project te hergebruiken:

- `omnivoice_utils.py` — laadt `k2-fsa/OmniVoice` op CUDA (`float16`) met automatische fallback naar `use_kernels=False`, en bevat `_normalize_dutch_tts_text(...)` voor getallen, jaartallen (`1100–1999`), procenten, decimalen, tijden, valuta en zinseinden.
- `example_render.py` — compact startscript dat je zo kan aanpassen voor een nieuw project.
- `generate_g1_omnivoice.py`, `generate_g1_feedback_omnivoice.py`, `generate_g2_omnivoice.py`, `generate_g3_omnivoice.py`, `generate_klas_arena_omnivoice.py` — de volledige productiescripts uit *De Schaal van M* als referentie.

## Gebruik in een nieuw project

1. Kopieer `omnivoice_utils.py` en `example_render.py` naar je nieuwe projectmap.
2. Vul `REF_AUDIO`, `REF_TEXT` en `ITEMS` in.
3. Voer uit met de OmniVoice CUDA-omgeving:

```powershell
C:\Users\Geert\AppData\Local\BuzzRecomp\QuestionStudio\omnivoice\environment-cuda-v1\Scripts\python.exe example_render.py
```
