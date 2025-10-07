# ASCII ULTRA V2
- Player no terminal (ANSI) e exportação MP4.
- SEM ÁUDIO por padrão (adicione sua música depois).
- URL: somente videoclipe (use `--cookies-from-browser` se bloquear).

## Instalação
```powershell
pip install -r requirements.txt
```
> Requer FFmpeg no PATH para exportar MP4.

## Exemplos
```powershell
# Player no terminal
python ascii_ultra.py --file ".\clip.mp4" --play --cols 120

# Exportar MP4 sem áudio
python ascii_ultra.py --file ".\clip.mp4" --to-video ".\out_ascii.mp4" --cols 140

# Preto e branco + blocos
python ascii_ultra.py --file ".\clip.mp4" --play --cols 100 --no-color --blocks
```
