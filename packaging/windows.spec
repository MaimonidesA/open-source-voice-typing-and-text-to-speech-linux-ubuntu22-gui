# Build two small launchers sharing the same Python libraries and speech assets.
# VoiceAudio keeps pipe handles; VoiceStudio is a regular windowed application.
from pathlib import Path
root = Path(SPECPATH).parent
a = Analysis(
    [str(root / 'windows_launcher.py')], pathex=[str(root)],
    binaries=[], datas=[(str(root / 'build/windows-assets'), 'bundled')],
    hiddenimports=['sounddevice'],
    excludes=['torch', 'transformers', 'accelerate', 'phonikud_tts', 'pyatspi'],
)
pyz = PYZ(a.pure)
gui = EXE(pyz, a.scripts, [], exclude_binaries=True, name='VoiceStudio', console=False)
audio = EXE(pyz, a.scripts, [], exclude_binaries=True, name='VoiceAudio', console=True)
coll = COLLECT(gui, audio, a.binaries, a.datas, name='VoiceStudio')
