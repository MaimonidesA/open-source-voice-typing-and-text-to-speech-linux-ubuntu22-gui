# Bundled components

Windows builds contain Python 3.11, Tcl/Tk, sounddevice/PortAudio, CFFI and
PyInstaller runtime components. Their notices are included by the Python and
PyInstaller distributions where available. Pinned pip versions are in
`requirements-windows.txt`; build tooling is pinned in the workflow.

Speech engines and default models are downloaded from their publishers during
the build, not from a developer's installed copies:

- [whisper.cpp v1.8.2](https://github.com/ggml-org/whisper.cpp/tree/v1.8.2), MIT.
  The multilingual small model comes from the
  [upstream converted Whisper models](https://huggingface.co/ggerganov/whisper.cpp).
- [Piper 2023.11.14-2](https://github.com/rhasspy/piper/tree/2023.11.14-2), MIT,
  with ONNX Runtime and eSpeak NG. This is the archived CLI release compatible
  with this application's persistent JSON protocol; it is not the newer Python
  Piper distribution. [eSpeak NG source and GPL license](https://github.com/espeak-ng/espeak-ng/tree/1.51).
- [Alba voice and model card](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_GB/alba/medium).
  The model card is retained beside the voice files.

Downloaded licenses are in `_internal/bundled/licenses`. Runtime archives,
checksums and model integrity hashes are recorded in `scripts/download_assets.py`.
Source and build instructions for the original releases are available at the
links above. Individual voice licenses may differ; inspect each model card
before redistributing additional voices.
