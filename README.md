# AUDIO_TO_TEXT_GPT

CLI y GUI (Tkinter) para convertir video/audio a texto usando Whisper (OpenAI).

## Características
- Entrada: video (.mp4, .mov, .mkv, .avi) o audio (.mp3, .wav, .m4a, .flac, .aac, .ogg).
- Extrae audio del video, divide en chunks configurables y transcribe cada uno.
- Salida en .txt o .docx.
- Carga `OPENAI_API_KEY` desde entorno o `.env`, o puedes escribirla en la GUI.

## Requisitos
- Python 3.9+
- ffmpeg instalado (requerido por moviepy/pydub)

Instalación de dependencias:
```bash
pip install -r requirements.txt
```

Configura tu API key en `.env` (o variable de entorno):
```
OPENAI_API_KEY=tu_api_key
```

## Uso (CLI)
```bash
python AUDIO_TO_TEXT_GPT.py \
  --input "ruta/al/archivo.mp4" \
  --output "ruta/salida/opcional" \
  --format txt \
  --chunk-minutes 10 \
  --language es \
  --verbose
```

## Uso (GUI)
```bash
python AUDIO_TO_TEXT_GPT.py --gui
# o simplemente
python AUDIO_TO_TEXT_GPT.py
```

Notas:
- `--output` es ruta base sin extensión; si se omite, se guarda junto al input.
- Usa `--format docx` para guardar en Word.
- Usa `--keep-chunks` para conservar los archivos temporales generados.

## Estructura del Proyecto
```
AUDIO_TO_TEXT_GPT/
├─ AUDIO_TO_TEXT_GPT.py
├─ README.md
├─ requirements.txt
└─ .env (no incluido en git)
```

## Licencia
MIT

## Notas
- Nunca compartas tus API keys.
- Si la transcripción falla, verifica que ffmpeg esté instalado y accesible.

