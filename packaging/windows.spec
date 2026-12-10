# Build two small launchers sharing the same Python libraries and speech assets.
# VoiceAudio keeps pipe handles; VoiceStudio is a regular windowed application.
from pathlib import Path
root = Path(SPECPATH).parent
assets = root / 'build/windows-assets'
binary_files, data_files = [], []
for item in assets.rglob('*'):
    if item.is_file():
        entry = (str(item), str(Path('bundled') / item.relative_to(assets).parent))
        (binary_files if item.suffix.lower() in {'.dll', '.exe'} else data_files).append(entry)
a = Analysis(
    [str(root / 'windows_launcher.py')], pathex=[str(root)],
    binaries=binary_files, datas=data_files,
    hiddenimports=['sounddevice'],
    excludes=['torch', 'transformers', 'accelerate', 'phonikud_tts', 'pyatspi'],
)
# Keep the discovered MSVC runtime beside each engine as well as Python. This
# avoids relying on Visual Studio or a separately installed redistributable.
for destination, source, kind in list(a.binaries):
    if Path(destination).name.lower().startswith(('msvcp', 'vcruntime', 'concrt', 'vcomp')):
        for folder in ('piper', 'whisper'):
            a.binaries.append((f'bundled/{folder}/{Path(destination).name}', source, kind))
pyz = PYZ(a.pure)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name='VoiceStudio', console=False)
audio = EXE(pyz, a.scripts, [], exclude_binaries=True, name='VoiceAudio', console=True)
coll = COLLECT(gui, audio, a.binaries, a.datas, name='VoiceStudio')
