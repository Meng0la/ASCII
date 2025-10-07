#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ASCII ULTRA V2 – robusto, sem OpenCV, com player no terminal e exportação MP4.
Padrão: SEM ÁUDIO (use --with-audio se quiser manter).
URL só para videoclipe (use --cookies-from-browser chrome se bloquear).
"""
import argparse, sys, os, time, shutil
from pathlib import Path

ASCII_RAMP_DEFAULT = "@%#*+=-:. "
ASCII_RAMP_BLOCKS  = "█▓▒░ ."
CHAR_ASPECT = 0.55

def ensure_deps(require_ytdlp=False):
    try:
        import numpy as np  # noqa
        from PIL import Image, ImageDraw, ImageFont  # noqa
        import moviepy.editor as mpy  # noqa
    except Exception as e:
        print("Dependências ausentes:", e)
        print("Instale com: pip install -r requirements.txt")
        sys.exit(1)
    if require_ytdlp:
        try:
            import yt_dlp  # noqa
        except Exception:
            print("Instale yt-dlp: pip install yt-dlp")
            sys.exit(1)

def load_font(font_path: str|None, size=14):
    from PIL import ImageFont
    if font_path and Path(font_path).exists():
        try:
            return ImageFont.truetype(font_path, size=size)
        except Exception:
            pass
    for fp in ["C:/Windows/Fonts/consola.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
               "/Library/Fonts/Menlo.ttc"]:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    return ImageFont.load_default()

def char_cell(font):
    try:
        bbox = font.getbbox("A")
        return (bbox[2]-bbox[0], bbox[3]-bbox[1])
    except Exception:
        try:
            return font.getsize("A")
        except Exception:
            return (8, 16)

def rgb_frame_to_ascii_image(frame_rgb, cols, font, ramp, color=True, invert=False, bg=(0,0,0), fg=(255,255,255)):
    import numpy as np
    from PIL import Image, ImageDraw

    h, w = frame_rgb.shape[:2]
    cw, ch = char_cell(font)
    scale = max(1, w / max(1, cols))
    rows = max(10, int((h / (scale / CHAR_ASPECT))))

    pil_rgb = Image.fromarray(frame_rgb, mode="RGB")
    small_rgb = pil_rgb.resize((cols, rows), resample=Image.BILINEAR)
    small_gray = small_rgb.convert("L")
    gray = np.asarray(small_gray, dtype="float32")
    if invert:
        gray = 255.0 - gray

    idx = (gray / 255.0) * (len(ramp) - 1)
    idx = idx.astype("int32")

    out_w = cols * cw
    out_h = rows * ch
    out = Image.new("RGB", (out_w, out_h), bg)
    draw = ImageDraw.Draw(out)

    if color:
        rgb_np = np.asarray(small_rgb, dtype="uint8")
        for y in range(rows):
            for x in range(cols):
                ch_ = ramp[idx[y, x]]
                r, g, b = map(int, rgb_np[y, x])
                draw.text((x*cw, y*ch), ch_, fill=(r,g,b), font=font)
    else:
        for y in range(rows):
            line = "".join(ramp[i] for i in idx[y])
            draw.text((0, y*ch), line, fill=fg, font=font)
    return out

def rgb_frame_to_ascii_text(frame_rgb, cols, ramp, color=False, invert=False):
    import numpy as np
    from PIL import Image

    h, w = frame_rgb.shape[:2]
    scale = max(1, w / max(1, cols))
    rows = max(10, int((h / (scale / CHAR_ASPECT))))

    pil_rgb = Image.fromarray(frame_rgb, mode="RGB")
    small_rgb = pil_rgb.resize((cols, rows), resample=Image.BILINEAR)
    gray = small_rgb.convert("L")
    gray_np = np.asarray(gray, dtype="uint8")
    if invert:
        gray_np = 255 - gray_np

    idx = ((gray_np.astype("float32") / 255.0) * (len(ramp) - 1)).astype("int32")

    lines = []
    if color:
        rgb_np = np.asarray(small_rgb, dtype="uint8")
        for y in range(idx.shape[0]):
            parts, last = [], None
            for x in range(idx.shape[1]):
                ch_ = ramp[idx[y, x]]
                r, g, b = rgb_np[y, x]
                seq = f"\x1b[38;2;{int(r)};{int(g)};{int(b)}m"
                if seq != last:
                    parts.append(seq); last = seq
                parts.append(ch_)
            parts.append("\x1b[0m")
            lines.append("".join(parts))
    else:
        for y in range(idx.shape[0]):
            lines.append("".join(ramp[idx[y, x]] for x in range(idx.shape[1])))
    return "\n".join(lines)

def play_terminal(input_path: Path, cols: int, fps: float|None, ramp: str, color: bool, invert: bool):
    import moviepy.editor as mpy, time
    clip = mpy.VideoFileClip(str(input_path))
    if fps is None:
        fps = clip.fps or 24
    frame_duration = 1.0 / fps

    if cols <= 0:
        cols = max(40, shutil.get_terminal_size((80, 24)).columns - 2)

    sys.stdout.write("\x1b[2J\x1b[H\x1b[?25l"); sys.stdout.flush()
    t0 = time.perf_counter()
    for i, frame in enumerate(clip.iter_frames(fps=fps, dtype="uint8")):
        txt = rgb_frame_to_ascii_text(frame, cols=cols, ramp=ramp, color=color, invert=invert)
        sys.stdout.write("\x1b[H"); sys.stdout.write(txt); sys.stdout.write("\x1b[0m"); sys.stdout.flush()
        target = (i+1)*frame_duration
        now = time.perf_counter() - t0
        sleep = target - now
        if sleep > 0: time.sleep(sleep)
    sys.stdout.write("\x1b[0m\x1b[?25h\n"); sys.stdout.flush()

def export_video_ascii(input_path: Path, out_path: Path, cols: int, fps: float|None,
                       ramp: str, color: bool, invert: bool, font_path: str|None,
                       keep_audio: bool):
    import numpy as np
    import moviepy.editor as mpy

    clip = mpy.VideoFileClip(str(input_path))
    if fps is None:
        fps = clip.fps or 24

    font = load_font(font_path, size=14)

    def _fx(frame_rgb):
        img = rgb_frame_to_ascii_image(frame_rgb, cols=cols, font=font, ramp=ramp, color=color, invert=invert)
        return np.array(img)

    ascii_clip = clip.fl_image(_fx).set_fps(fps)
    if keep_audio and clip.audio is not None:
        ascii_clip = ascii_clip.set_audio(clip.audio)
    else:
        ascii_clip = ascii_clip.without_audio()

    ascii_clip.write_videofile(
        str(out_path),
        codec="libx264",
        audio_codec="aac" if ascii_clip.audio is not None else None,
        fps=fps,
        threads=4,
        preset="medium"
    )

def download_youtube(url: str, outdir: Path, cookies=None, cookies_from_browser=None) -> Path:
    from yt_dlp import YoutubeDL
    outdir.mkdir(parents=True, exist_ok=True)
    ydl_opts = {
        "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/mp4",
        "merge_output_format": "mp4",
        "outtmpl": str(outdir / "%(title).200B.%(ext)s"),
        "noprogress": False,
        "quiet": True,
        "extractor_args": {"youtube": {"player_client": ["android"]}},
    }
    if cookies: ydl_opts["cookiefile"] = cookies
    if cookies_from_browser:
        parts = cookies_from_browser.split(":")
        ydl_opts["cookiesfrombrowser"] = tuple(parts)

    with YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if "requested_downloads" in info and info["requested_downloads"]:
            filepath = Path(info["requested_downloads"][0]["filepath"])
        else:
            filepath = Path(ydl.prepare_filename(info))
    if not filepath.exists():
        raise FileNotFoundError("Falha ao localizar arquivo baixado.")
    return filepath

def main():
    p = argparse.ArgumentParser(description="ASCII ULTRA V2 – player no terminal e exportador MP4 (SEM ÁUDIO por padrão).")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--url", help="URL do vídeo do YouTube (APENAS VÍDEO CLIP)")
    src.add_argument("--file", help="Caminho para arquivo local de vídeo")

    p.add_argument("--cols", type=int, default=120, help="Largura em colunas (0 = auto no terminal)")
    p.add_argument("--fps", type=float, default=None, help="FPS de saída (padrão: o do vídeo)")
    p.add_argument("--ramp", type=str, default=ASCII_RAMP_DEFAULT, help="Mapa de densidade de caracteres")
    p.add_argument("--blocks", action="store_true", help="Usar rampa estilo blocos (█▓▒░)")
    p.add_argument("--invert", action="store_true", help="Inverter luminosidade")
    p.add_argument("--no-color", action="store_true", help="PB (sem cor)")
    p.add_argument("--font", type=str, default=None, help="Fonte monoespaçada .ttf (para exportar vídeo)")

    p.add_argument("--play", action="store_true", help="Reproduz no terminal (ANSI)")
    p.add_argument("--to-video", type=str, default=None, help="Exporta para MP4 nesse caminho")

    p.add_argument("--cookies", type=str, default=None, help="Arquivo cookies.txt exportado")
    p.add_argument("--cookies-from-browser", type=str, default=None, help="chrome | edge | firefox | 'chrome:Profile 1'")

    p.add_argument("--with-audio", action="store_true", help="(opcional) manter áudio do vídeo ao exportar MP4")
    p.add_argument("--workdir", type=str, default="./ascii_work_ultra", help="Pasta de trabalho/temporários")
    args = p.parse_args()

    ramp = ASCII_RAMP_BLOCKS if args.blocks else (args.ramp or ASCII_RAMP_DEFAULT)
    color = not args.no_color

    ensure_deps(require_ytdlp=bool(args.url))

    if args.url:
        print("AVISO: URL funciona APENAS com VÍDEO CLIP. Use --cookies-from-browser se houver bloqueio.")
    workdir = Path(args.workdir); workdir.mkdir(parents=True, exist_ok=True)

    if args.url:
        try:
            input_path = download_youtube(args.url, workdir, cookies=args.cookies, cookies_from_browser=args.cookies_from_browser)
        except Exception as e:
            print("Falha ao baixar via YouTube:", e); sys.exit(1)
    else:
        input_path = Path(args.file).expanduser().resolve()
        if not input_path.exists():
            print("Arquivo não encontrado:", input_path); sys.exit(1)

    if args.play:
        play_terminal(input_path, cols=args.cols, fps=args.fps, ramp=ramp, color=color, invert=args.invert)

    if args.to_video:
        out_path = Path(args.to_video)
        print("Exportando MP4 ASCII... (sem áudio por padrão)")
        export_video_ascii(input_path, out_path, cols=args.cols, fps=args.fps, ramp=ramp,
                           color=color, invert=args.invert, font_path=args.font, keep_audio=args.with_audio)
        print("Pronto:", out_path)

    if not args.play and not args.to_video:
        print("Use --play e/ou --to-video."); sys.exit(0)

if __name__ == "__main__":
    main()
