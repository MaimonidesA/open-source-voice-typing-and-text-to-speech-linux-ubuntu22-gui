# Install Voice Studio

Voice Studio runs locally after installation. No API key, Python setup on Windows,
Docker, GPU, or Ollama is required for basic dictation and reading. Downloads are
needed during Linux setup and Windows package builds. The Windows installer
contains the default engines and models for offline use.

## Ubuntu: one setup command

Target: Ubuntu 22.04 or 24.04, x86-64, a graphical desktop with a microphone.
Allow a few GB of free space for source builds and models. Setup may take several
minutes; `small` is a roughly 466 MiB multilingual Whisper model.

```bash
sudo apt update
sudo apt install -y git python3
git clone --branch voice-studio https://github.com/MaimonidesA/open-source-voice-typing-and-text-to-speech-linux-ubuntu22-gui.git VoiceStudio
cd VoiceStudio
./install.sh --piper
```

Run the installer as your normal desktop user. It requests `sudo` for system
packages and keyboard input permissions. Log out and back in once setup finishes,
then open **Voice Studio** in the applications menu.

The installer installs the GUI, accessibility, microphone, clipboard, playback and
build dependencies through apt; builds pinned whisper.cpp; downloads and checks
the selected model; adds a launcher; and enables the ydotool input daemon. Input
access uses a dedicated group and a mode-0660 udev rule. It does not install GPU
drivers or change your existing keyboard shortcuts.

`--piper` adds a compatible CPU neural reader, the voice catalog, and the British
Alba voice. Without it, the reader uses Speech Dispatcher/eSpeak NG. Piper's
compatible CLI release is archived upstream; it is deliberately pinned. The
runtime and voice files are downloaded assets, **not included in a Git clone**.

| Option | Effect |
|---|---|
| `--dry-run` | Show the plan without installing, writing files, or downloading |
| `--model base` | Smaller multilingual model; defaults to `small` |
| `--model small.en` | English-only model; `.en` does not transcribe Hebrew |
| `--cuda` | Build Whisper for an already installed CUDA toolkit (`nvcc` in PATH) |
| `--no-autotype` | Skip input permissions and ydotool; use manual copy/paste |
| `--autostart` | Add desktop-login startup, unless the existing GUI service is enabled |

Rerunning is supported. Existing dictation and reader settings are preserved;
when adding Piper to an existing installation, select **piper** and the new voice
in Settings → Reader. Existing Whisper settings also stay selected; choose the
new executable/model in Settings if you intend to change them. Keep the checkout
in its installation location because the launcher points to it.

In GNOME Settings → Keyboard → Custom Shortcuts, bind these commands using the
absolute path of your checkout (`pwd` prints it):

| Shortcut | Command |
|---|---|
| Super+H | `/absolute/path/VoiceStudio/voice-toggle` |
| Super+R | `/absolute/path/VoiceStudio/voice-read` |
| Super+Shift+T | `/absolute/path/VoiceStudio/voice-translate` |

Verify from the checkout:

```bash
./voice_typing.py doctor
systemctl --user status ydotoold.service
python3 voice_studio.py
```

`doctor` checks the selected transcription engine. Ollama/Transformers fields may
be false when using Whisper. Select your microphone and speaker under Settings →
Audio devices. Dictate a sentence, then test the shortcut in a plain text editor.
If the target window changes during recording, the transcript stays on the
clipboard. Copy a paragraph into Reader and check Play, Pause, Resume and Stop.

## Windows: native installer

Target: Windows 10/11, x64. Windows support is a **preview**: automated Windows
checks cover the native clipboard, application startup and bundled speech
engines. Real microphone hardware, global shortcuts and multi-monitor popups
still need testing on a Windows desktop.

Download `VoiceStudio-Setup-windows-x64.exe` from the repository's
[Releases](https://github.com/MaimonidesA/open-source-voice-typing-and-text-to-speech-linux-ubuntu22-gui/releases).
Development builds are also available under **Artifacts** on a successful
[Installers workflow run](https://github.com/MaimonidesA/open-source-voice-typing-and-text-to-speech-linux-ubuntu22-gui/actions/workflows/installers.yml).
GitHub wraps workflow artifacts in a ZIP; extract it before running the installer.

Run the `.exe` as your regular user. It installs under your user profile, adds a
Start menu entry, and offers optional desktop and startup shortcuts. Python,
PortAudio, CPU Whisper, its multilingual small model, Piper and the Alba voice
are included. The installer does not need administrator rights. Preview builds
are unsigned, so Windows may show an unknown-publisher prompt.

Open **Voice Studio**, allow desktop microphone access in Windows privacy
settings, and choose your microphone and speaker in Settings. Shortcuts are
registered while Studio is running:

| Shortcut | Action |
|---|---|
| Ctrl+Alt+Space | Start/stop dictation into the focused application |
| Ctrl+Alt+R | Read selected text; toggle existing playback |
| Ctrl+Alt+T | Translate selected text (requires optional Ollama) |

Win+H remains Windows' built-in dictation shortcut. If another application owns a
shortcut, Studio reports the conflict and its buttons remain available. Automatic
pasting uses the Windows clipboard and checks that the original window still has
focus. Windows may block input into applications running as administrator.
Reading a selection copies it to the clipboard. Closing Studio hides it;
reopen it from Start, or use Settings → Quit to exit.

Settings, recordings and logs are under `%LOCALAPPDATA%\VoiceStudio`. The app and
bundled assets are under `%LOCALAPPDATA%\Programs\Voice Studio`. Additional
voices download into your user data directory. Uninstalling through Windows Apps
removes the program and shortcuts while preserving settings and recordings.

## Optional features and updates

- **Local AI / translation:** install [Ollama](https://ollama.com/download),
  download an appropriate model, then select it in Settings → Local AI. These
  larger optional models are not in either installer. Dictation uses Whisper
  independently of Ollama.
- **More voices:** Settings → Reader → Get more voices. Downloading requires
  internet; playback then works offline. Hebrew also needs the optional
  `requirements-hebrew-tts.txt` dependencies and is not included in the Windows
  preview bundle.
- **Linux GPU Piper:** `./scripts/setup_piper_gpu_runtime.sh`, then enable
  Settings → Performance → Use GPU Piper runtime. This is separate from the
  portable CPU setup. Windows preview includes CPU engines only.
- **Linux updates:** quit Studio, run `git pull --ff-only` in the checkout, then
  rerun the installer if requirements changed. Relaunch from the applications
  menu. For an existing systemd-managed setup, use
  `systemctl --user restart voice-typing-gui.service`.
- **Windows updates:** quit Studio and run the newer installer. Keep the same
  destination; settings and recordings are preserved.

To remove Linux autostart, delete `~/.config/autostart/voice-studio.desktop`.
Remove the launcher at `~/.local/share/applications/voice-studio.desktop` when
removing the checkout. If ydotool is used only by this app, disable it with
`systemctl --user disable --now ydotoold.service`; remove the installer-created
user unit, `/etc/udev/rules.d/70-voice-typing-uinput.rules` and
`/etc/modules-load.d/voice-typing.conf`, and remove yourself from the
`voice-typing-input` group. Shared system packages and existing services are not
automatically deleted. Settings and recordings can be retained independently.

## Build the Windows installer

The [workflow](.github/workflows/installers.yml) builds on Windows Server 2022
with Python 3.11 x64. It verifies downloads, tests native helpers, starts the
packaged Tk app, transcribes an upstream sample with Whisper, synthesizes audio
with Piper, then packages an installer with Inno Setup. It does not test a real
microphone or inject keys into a user's applications.

For a local Windows build, install Python 3.11 x64 and Inno Setup 6, then run in
PowerShell from the checkout:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-windows.txt pyinstaller==6.16.0 pytest
.\.venv\Scripts\python.exe scripts/download_assets.py build/windows-assets
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm packaging/windows.spec
.\.venv\Scripts\python.exe scripts/check_windows_bundle.py
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" packaging/windows.iss
```

Output: `dist/VoiceStudio-Setup-windows-x64.exe`. The unpacked app is in
`dist/VoiceStudio`. Its two small executables share one set of Python libraries
and models; the second executable provides audio control pipes without a console
window. All dictation, reading and UI logic remains shared with Linux.

## Docker and WSL

Docker is not required and this repository has no supported GUI container setup.
A Linux container needs host display, audio, clipboard and input integration; it
does not provide native Windows desktop integration by itself.

WSL2/WSLg can run Linux GUI apps, but it does not provide a complete Linux desktop
or let this app's Linux accessibility/input tools control Windows applications.
Use the native Windows preview for Windows testing. An experimental WSL manual
workflow can use `./install.sh --no-autotype --piper` inside Ubuntu, followed by
`python3 voice_studio.py`; record with the buttons and copy/paste manually. WSL
microphone operation has not been validated for this app. See Microsoft's
[WSLg documentation](https://github.com/microsoft/wslg) and
[Linux GUI app guide](https://learn.microsoft.com/en-us/windows/wsl/tutorials/gui-apps).
