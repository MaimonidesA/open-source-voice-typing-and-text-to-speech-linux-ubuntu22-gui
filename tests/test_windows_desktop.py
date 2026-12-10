import ctypes
import sys

import pytest
import windows_desktop

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Native Windows desktop APIs")


def test_sendinput_structure_has_windows_x64_layout():
    assert ctypes.sizeof(windows_desktop.INPUT) == 40


def test_unicode_clipboard_and_conditional_update():
    original = windows_desktop.read_clipboard()
    try:
        assert windows_desktop.write_clipboard("Voice Studio שלום café 🎙")
        assert windows_desktop.read_clipboard() == "Voice Studio שלום café 🎙"
        sequence = windows_desktop.user.GetClipboardSequenceNumber()
        assert windows_desktop.write_clipboard("newer")
        assert not windows_desktop.write_clipboard("stale", expected_sequence=sequence)
        assert windows_desktop.read_clipboard() == "newer"
    finally:
        windows_desktop.write_clipboard(original)
