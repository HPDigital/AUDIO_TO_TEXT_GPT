"""
AUDIO_TO_TEXT_GPT - CLI/GUI para convertir video/audio a texto usando OpenAI Whisper.

Características clave:
- Acepta entrada en video (mp4, mov, mkv, avi) o audio (mp3, wav, m4a, flac, aac, ogg).
- Extrae audio de video, divide en chunks configurables y transcribe cada uno.
- Guarda la salida en .txt o .docx.
- Lee OPENAI_API_KEY desde entorno (.env opcional) o campo en GUI.

Requisitos del sistema:
- ffmpeg instalado (requerido por moviepy/pydub).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Callable, List, Optional

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None

from openai import OpenAI
# Compatibilidad con MoviePy 2.x y 1.x
try:
    from moviepy import VideoFileClip  # MoviePy 2.x
except Exception:  # fallback a 1.x
    from moviepy.editor import VideoFileClip

# Python 3.13+: el módulo estándar 'audioop' fue removido.
# pydub necesita 'audioop' o el backport. Verificamos antes de importar pydub.
try:
    import audioop as _audioop  # proporcionado por audioop-lts en 3.13
except Exception:
    try:
        import pyaudioop as _audioop  # backport alternativo si existe
    except Exception:
        # Mensaje claro para guiar instalación
        raise RuntimeError(
            "No se encontró 'audioop'. En Python 3.13 instala el backport: pip install audioop-lts"
        )

from pydub import AudioSegment


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(level=level, format="%(levelname)s: %(message)s")


def is_video_file(path: Path) -> bool:
    return path.suffix.lower() in {".mp4", ".mov", ".mkv", ".avi"}


def is_audio_file(path: Path) -> bool:
    return path.suffix.lower() in {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg"}


def load_api_key(env_var: str = "OPENAI_API_KEY") -> str:
    if load_dotenv is not None:
        try:
            load_dotenv()
        except Exception:
            pass
    api_key = os.getenv(env_var)
    if not api_key:
        raise RuntimeError(
            f"No se encontró {env_var}. Define la variable de entorno o un archivo .env con {env_var}=..."
        )
    return api_key


def extract_audio(input_video: Path, output_audio: Path) -> Path:
    logging.info(f"Extrayendo audio: {input_video} -> {output_audio}")
    video = None
    try:
        video = VideoFileClip(str(input_video))
        output_audio.parent.mkdir(parents=True, exist_ok=True)
        video.audio.write_audiofile(str(output_audio), verbose=False, logger=None)
    finally:
        try:
            if video is not None:
                video.close()
        except Exception:
            pass
    return output_audio


def split_audio(input_audio: Path, chunk_minutes: int, tmp_dir: Path) -> List[Path]:
    if chunk_minutes <= 0:
        raise ValueError("chunk_minutes debe ser > 0")
    logging.info(f"Dividiendo audio en chunks de {chunk_minutes} minutos")
    audio = AudioSegment.from_file(str(input_audio))
    chunk_ms = chunk_minutes * 60 * 1000
    total_ms = len(audio)

    tmp_dir.mkdir(parents=True, exist_ok=True)
    chunks: List[Path] = []
    start = 0
    idx = 0
    while start < total_ms:
        end = min(start + chunk_ms, total_ms)
        segment = audio[start:end]
        idx += 1
        out_path = tmp_dir / f"chunk_{idx:04d}.mp3"
        segment.export(str(out_path), format="mp3")
        chunks.append(out_path)
        logging.debug(f"Chunk {idx}: {start/60000:.2f}–{end/60000:.2f} min -> {out_path.name}")
        start = end
    logging.info(f"Total chunks: {len(chunks)}")
    return chunks


def transcribe_files(
    files: List[Path],
    client: OpenAI,
    model: str = "whisper-1",
    language: Optional[str] = None,
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
    stop_event: Optional[threading.Event] = None,
) -> str:
    full_text_parts: List[str] = []
    for i, path in enumerate(files, start=1):
        if stop_event is not None and stop_event.is_set():
            logging.info("Transcripción cancelada por el usuario")
            break
        logging.info(f"Transcribiendo chunk {i}/{len(files)}: {path.name}")
        if progress_cb:
            try:
                progress_cb(i - 1, len(files), f"Iniciando {path.name}")
            except Exception:
                pass
        with open(path, "rb") as f:
            kwargs = {"model": model, "file": f}
            if language:
                kwargs["language"] = language
            transcription = client.audio.transcriptions.create(**kwargs)
        texto = getattr(transcription, "text", "")
        full_text_parts.append(texto)
        if progress_cb:
            try:
                progress_cb(i, len(files), f"Completado {path.name}")
            except Exception:
                pass
    return "\n\n".join(full_text_parts).strip()


def save_output(text: str, output_path: Path, fmt: str) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fmt = fmt.lower()
    if fmt == "txt":
        output_path = output_path.with_suffix(".txt")
        output_path.write_text(text, encoding="utf-8")
        logging.info(f"Texto guardado en: {output_path}")
        return output_path
    elif fmt == "docx":
        try:
            from docx import Document
        except Exception as e:
            raise RuntimeError("Falta dependencia 'python-docx' para guardar DOCX") from e
        output_path = output_path.with_suffix(".docx")
        doc = Document()
        for paragraph in text.splitlines():
            doc.add_paragraph(paragraph)
        doc.save(str(output_path))
        logging.info(f"DOCX guardado en: {output_path}")
        return output_path
    else:
        raise ValueError("Formato no soportado. Usa 'txt' o 'docx'.")


def derive_output_path(input_path: Path, output: Optional[Path]) -> Path:
    if output:
        return output
    return input_path.with_suffix("")


def run_pipeline(
    input_path: Path,
    output: Optional[Path],
    fmt: str,
    chunk_minutes: int,
    language: Optional[str],
    keep_chunks: bool,
    verbose: bool,
    api_key_override: Optional[str] = None,
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
    stop_event: Optional[threading.Event] = None,
) -> int:
    setup_logging(verbose)

    if not input_path.exists():
        logging.error(f"No existe el archivo de entrada: {input_path}")
        return 1

    try:
        api_key = api_key_override if api_key_override else load_api_key()
    except Exception as e:
        logging.error(str(e))
        return 1

    client = OpenAI(api_key=api_key)

    work_dir = input_path.parent
    tmp_dir = work_dir / ".tmp_chunks"

    
    audio_source: Path
    try:
        if is_video_file(input_path):
            audio_source = work_dir / f"{input_path.stem}.audio.mp3"
            extract_audio(input_path, audio_source)
        elif is_audio_file(input_path):
            audio_source = input_path
        else:
            logging.error(
                "Extensión de entrada no soportada. Usa video (mp4/mov/mkv/avi) o audio (mp3/wav/m4a/flac/aac/ogg)"
            )
            return 1
    except Exception as e:
        logging.error(f"Error extrayendo audio: {e}")
        return 1

    
    try:
        chunks = split_audio(audio_source, chunk_minutes, tmp_dir)
        if not chunks:
            logging.error("No se generaron chunks de audio")
            return 1
        full_text = transcribe_files(
            chunks, client, language=language, progress_cb=progress_cb, stop_event=stop_event
        )
    except Exception as e:
        logging.error(f"Error durante la transcripción: {e}")
        return 1
    finally:
        if not keep_chunks and tmp_dir.exists():
            
            try:
                for p in sorted(tmp_dir.glob("*")):
                    try:
                        p.unlink()
                    except Exception:
                        pass
                tmp_dir.rmdir()
            except Exception:
                pass

    
    try:
        output_base = derive_output_path(input_path, output)
        save_output(full_text, output_base, fmt)
    except Exception as e:
        logging.error(f"Error guardando la salida: {e}")
        return 1

    logging.info("Proceso completado correctamente")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Convierte video/audio a texto usando OpenAI Whisper")
    parser.add_argument("--gui", action="store_true", help="Abrir interfaz gráfica (Tkinter)")
    parser.add_argument("--input", "-i", type=Path, help="Ruta al archivo de entrada (video/audio)")
    parser.add_argument("--output", "-o", type=Path, help="Ruta base de salida (sin extensión). Por defecto, al lado del input")
    parser.add_argument("--format", "-f", choices=["txt", "docx"], default="txt", help="Formato de salida")
    parser.add_argument("--chunk-minutes", "-c", type=int, default=10, help="Tamaño de chunk en minutos (por defecto 10)")
    parser.add_argument("--language", "-l", type=str, help="Idioma del audio (ej. 'es'). Si se omite, detección automática")
    parser.add_argument("--keep-chunks", action="store_true", help="Conservar archivos temporales de chunks")
    parser.add_argument("--verbose", "-v", action="store_true", help="Logs verbosos")

    
    if argv is None and len(sys.argv) == 1:
        return launch_gui()

    
    if argv is None and "--gui" in sys.argv:
        return launch_gui()

    args = parser.parse_args(argv)

    if args.gui:
        return launch_gui()

    if not args.input:
        print("Error: Debes indicar --input o usar --gui")
        return 2

    return run_pipeline(
        input_path=args.input,
        output=args.output,
        fmt=args.format,
        chunk_minutes=args.chunk_minutes,
        language=args.language,
        keep_chunks=args.keep_chunks,
        verbose=args.verbose,
    )


def launch_gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox
    from tkinter import ttk
    import queue

    class TextQueueHandler(logging.Handler):
        def __init__(self, q: "queue.Queue[str]") -> None:
            super().__init__()
            self.q = q

        def emit(self, record: logging.LogRecord) -> None:
            try:
                msg = self.format(record)
            except Exception:
                msg = record.getMessage()
            self.q.put(msg)

    class App(tk.Tk):
        def __init__(self) -> None:
            super().__init__()
            self.title("AUDIO_TO_TEXT_GPT - Transcripción con Whisper")
            self.geometry("1000x700")
            self.minsize(900, 600)

            self.stop_event = threading.Event()
            self.log_queue: "queue.Queue[str]" = queue.Queue()

            
            self.logger = logging.getLogger()
            self.logger.setLevel(logging.INFO)
            self.queue_handler = TextQueueHandler(self.log_queue)
            fmt = logging.Formatter("%(levelname)s: %(message)s")
            self.queue_handler.setFormatter(fmt)
            self.logger.addHandler(self.queue_handler)

            self._build_ui()
            self.after(100, self._poll_log_queue)

        def _build_ui(self) -> None:
            pad = {"padx": 10, "pady": 8}

            
            frm_file = ttk.LabelFrame(self, text="Archivo de entrada")
            frm_file.pack(fill="x", **pad)

            self.var_input = tk.StringVar()
            ent_input = ttk.Entry(frm_file, textvariable=self.var_input)
            ent_input.pack(side="left", fill="x", expand=True, padx=(10, 5), pady=10)
            ttk.Button(frm_file, text="Buscar...", command=self._choose_input).pack(side="left", padx=10)

            
            frm_out = ttk.LabelFrame(self, text="Salida")
            frm_out.pack(fill="x", **pad)
            self.var_output = tk.StringVar()
            ent_output = ttk.Entry(frm_out, textvariable=self.var_output)
            ent_output.pack(side="left", fill="x", expand=True, padx=(10, 5), pady=10)
            ttk.Button(frm_out, text="Guardar como...", command=self._choose_output).pack(side="left", padx=10)
            ttk.Label(frm_out, text="(Ruta base; se añadirá .txt o .docx)").pack(side="left", padx=10)

            
            frm_opts = ttk.LabelFrame(self, text="Opciones")
            frm_opts.pack(fill="x", **pad)

            self.var_format = tk.StringVar(value="txt")
            ttk.Label(frm_opts, text="Formato:").grid(row=0, column=0, sticky="w", padx=10, pady=6)
            ttk.Radiobutton(frm_opts, text="TXT", value="txt", variable=self.var_format).grid(row=0, column=1, sticky="w")
            ttk.Radiobutton(frm_opts, text="DOCX", value="docx", variable=self.var_format).grid(row=0, column=2, sticky="w")

            ttk.Label(frm_opts, text="Chunk (min):").grid(row=0, column=3, sticky="e", padx=(20, 5))
            self.var_chunk = tk.IntVar(value=10)
            spn_chunk = ttk.Spinbox(frm_opts, from_=1, to=120, textvariable=self.var_chunk, width=6)
            spn_chunk.grid(row=0, column=4, sticky="w")

            ttk.Label(frm_opts, text="Idioma (opcional, ej. es):").grid(row=0, column=5, sticky="e", padx=(20, 5))
            self.var_lang = tk.StringVar()
            ttk.Entry(frm_opts, textvariable=self.var_lang, width=10).grid(row=0, column=6, sticky="w")

            self.var_keep = tk.BooleanVar(value=False)
            ttk.Checkbutton(frm_opts, text="Conservar chunks", variable=self.var_keep).grid(row=1, column=1, sticky="w", padx=(0, 10))
            self.var_verbose = tk.BooleanVar(value=True)
            ttk.Checkbutton(frm_opts, text="Verbose", variable=self.var_verbose).grid(row=1, column=2, sticky="w")

            ttk.Label(frm_opts, text="API Key (opcional):").grid(row=1, column=3, sticky="e", padx=(20, 5))
            self.var_api = tk.StringVar()
            ttk.Entry(frm_opts, textvariable=self.var_api, show="*", width=30).grid(row=1, column=4, columnspan=3, sticky="w")

            for i in range(7):
                frm_opts.grid_columnconfigure(i, weight=1)

            
            frm_prog = ttk.LabelFrame(self, text="Progreso")
            frm_prog.pack(fill="x", **pad)
            self.progress = ttk.Progressbar(frm_prog, orient="horizontal", mode="determinate")
            self.progress.pack(fill="x", padx=10, pady=8)
            self.var_prog_label = tk.StringVar(value="Esperando...")
            ttk.Label(frm_prog, textvariable=self.var_prog_label).pack(anchor="w", padx=12, pady=(0, 8))

            
            frm_ctrl = ttk.Frame(self)
            frm_ctrl.pack(fill="x", **pad)
            self.btn_start = ttk.Button(frm_ctrl, text="Iniciar", command=self._on_start)
            self.btn_start.pack(side="left", padx=10)
            self.btn_stop = ttk.Button(frm_ctrl, text="Detener", command=self._on_stop, state="disabled")
            self.btn_stop.pack(side="left")
            self.btn_clear = ttk.Button(frm_ctrl, text="Limpiar log", command=self._clear_log)
            self.btn_clear.pack(side="left", padx=10)

            
            frm_log = ttk.LabelFrame(self, text="Log")
            frm_log.pack(fill="both", expand=True, **pad)
            self.txt_log = tk.Text(frm_log, wrap="word")
            self.txt_log.pack(side="left", fill="both", expand=True)
            scroll = ttk.Scrollbar(frm_log, command=self.txt_log.yview)
            scroll.pack(side="right", fill="y")
            self.txt_log.configure(yscrollcommand=scroll.set)

        def _choose_input(self) -> None:
            filename = filedialog.askopenfilename(
                title="Selecciona archivo de entrada",
                filetypes=[
                    ("Video/Audio", ".mp4 .mov .mkv .avi .mp3 .wav .m4a .flac .aac .ogg"),
                    ("Todos", "*.*"),
                ],
            )
            if filename:
                self.var_input.set(filename)
                p = Path(filename)
                self.var_output.set(str(p.with_suffix("")))

        def _choose_output(self) -> None:
            initial = self.var_output.get().strip()
            if not initial:
                initial = str(Path(self.var_input.get()).with_suffix("")) if self.var_input.get() else "salida"
            filename = filedialog.asksaveasfilename(
                title="Selecciona ruta base de salida",
                initialfile=Path(initial).name,
                defaultextension=".txt",
                filetypes=[("Texto", ".txt"), ("Word", ".docx"), ("Todos", "*.*")],
            )
            if filename:
                self.var_output.set(str(Path(filename).with_suffix("")))

        def _set_running(self, running: bool) -> None:
            self.btn_start.configure(state="disabled" if running else "normal")
            self.btn_stop.configure(state="normal" if running else "disabled")

        def _on_start(self) -> None:
            inp = self.var_input.get().strip()
            if not inp:
                messagebox.showwarning("Falta entrada", "Selecciona un archivo de entrada")
                return
            input_path = Path(inp)
            output = Path(self.var_output.get().strip()) if self.var_output.get().strip() else None
            fmt = self.var_format.get()
            chunk = int(self.var_chunk.get())
            lang = self.var_lang.get().strip() or None
            keep = bool(self.var_keep.get())
            verbose = bool(self.var_verbose.get())
            api_key = self.var_api.get().strip() or None

            self.stop_event.clear()
            self._set_running(True)
            self.progress.configure(value=0, maximum=100)
            self.var_prog_label.set("Preparando...")

            def progress_cb(done: int, total: int, msg: str) -> None:
                percent = 0 if total == 0 else int((done / total) * 100)
                self.progress.configure(value=percent)
                self.var_prog_label.set(f"{percent}% - {msg}")

            def worker() -> None:
                logging.getLogger().addHandler(self.queue_handler)
                try:
                    code = run_pipeline(
                        input_path=input_path,
                        output=output,
                        fmt=fmt,
                        chunk_minutes=chunk,
                        language=lang,
                        keep_chunks=keep,
                        verbose=verbose,
                        api_key_override=api_key,
                        progress_cb=progress_cb,
                        stop_event=self.stop_event,
                    )
                    if code == 0:
                        self.var_prog_label.set("Completado")
                        messagebox.showinfo("Listo", "Proceso completado correctamente")
                    else:
                        self.var_prog_label.set("Finalizado con errores")
                        messagebox.showerror("Error", "Ocurrió un error durante el proceso. Revisa el log.")
                except Exception as e:
                    logging.exception("Error no controlado")
                    self.var_prog_label.set("Error")
                    messagebox.showerror("Error", str(e))
                finally:
                    try:
                        logging.getLogger().removeHandler(self.queue_handler)
                    except Exception:
                        pass
                    self._set_running(False)

            threading.Thread(target=worker, daemon=True).start()

        def _on_stop(self) -> None:
            if messagebox.askyesno("Detener", "¿Deseas detener el proceso actual?"):
                self.stop_event.set()

        def _clear_log(self) -> None:
            self.txt_log.delete("1.0", tk.END)

        def _poll_log_queue(self) -> None:
            try:
                while True:
                    line = self.log_queue.get_nowait()
                    self.txt_log.insert(tk.END, line + "\n")
                    self.txt_log.see(tk.END)
            except queue.Empty:
                pass
            self.after(150, self._poll_log_queue)

    setup_logging(verbose=True)
    app = App()
    app.mainloop()
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 1 or "--gui" in sys.argv:
        raise SystemExit(launch_gui())
    raise SystemExit(main())
