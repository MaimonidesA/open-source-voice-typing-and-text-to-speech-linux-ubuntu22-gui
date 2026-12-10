"""Popup behavior with real Tk widgets and silent playback controls.

Run with xvfb-run -a python3 -m pytest tests/test_reader_subtitles.py.
"""

from types import SimpleNamespace
import tkinter as tk

import pytest

from reader_subtitles import ReaderSubtitlePopup
from studio_widgets import Fonts


class Reader:
    sid = 1
    paused = False

    def active_session_id(self):
        return self.sid

    def is_paused(self):
        return self.paused

    def pause_or_resume(self):
        self.paused = not self.paused

    def stop(self):
        self.sid = None
        self.paused = False


class Passage:
    sid = 1
    raw = "First sentence. Second sentence."
    word = 0

    def subtitle_passage(self, sid):
        return (self.raw, self.word) if sid == self.sid else ("", 0)


@pytest.fixture
def popup():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk needs a display; run under xvfb-run")
    root.withdraw()
    app = SimpleNamespace(
        root=root, reader=Reader(), reader_panel=Passage(), fonts=Fonts(root),
        reading_config={"reader_subtitles_enabled": True, "highlight_words_enabled": True},
        typing_config={}, badge=SimpleNamespace(_shown=False, HEIGHT=58),
    )
    widget = ReaderSubtitlePopup(app, lambda _root: (0, 0, 1280, 720))
    yield widget, app
    root.destroy()


def sync(widget, app):
    widget.sync()
    app.root.update()


def bold_word(widget):
    ranges = widget.caption.tag_ranges("word")
    return widget.caption.get(*ranges) if ranges else ""


def test_subtitles_follow_sentence_and_word_without_opening_studio(popup):
    widget, app = popup
    sync(widget, app)
    assert app.root.state() == "withdrawn"
    assert widget.win.winfo_viewable() and widget.win.overrideredirect()
    assert widget.caption.get("1.0", "end-1c") == "First sentence."
    assert bold_word(widget) == "First"
    app.reader_panel.word = 2
    sync(widget, app)
    assert widget.caption.get("1.0", "end-1c") == "Second sentence."
    assert bold_word(widget) == "Second"


def test_pause_keeps_caption_resume_continues_stop_dismisses(popup):
    widget, app = popup
    app.reader_panel.word = 1
    sync(widget, app)
    widget.pause_resume()
    app.root.update()
    assert app.reader.paused and widget.win.winfo_viewable()
    assert widget.pause_button.cget("text") == "Resume"
    assert bold_word(widget) == "sentence."
    widget.pause_resume()
    assert not app.reader.paused and widget.pause_button.cget("text") == "Pause"
    assert bold_word(widget) == "sentence."
    widget.stop()
    sync(widget, app)
    assert not widget.win.winfo_viewable()
    # A queued caption update from the stopped session cannot reopen it.
    app.reader_panel.word = 2
    sync(widget, app)
    assert not widget.win.winfo_viewable()


def test_settings_apply_during_reading_and_paused(popup):
    widget, app = popup
    sync(widget, app)
    app.reading_config["highlight_words_enabled"] = False
    sync(widget, app)
    assert not bold_word(widget)
    app.reading_config["reader_subtitles_enabled"] = False
    sync(widget, app)
    assert not widget.win.winfo_viewable()
    app.reader.paused = True
    app.reader_panel.word = 2
    app.reading_config["reader_subtitles_enabled"] = True
    sync(widget, app)
    assert widget.win.winfo_viewable() and widget.pause_button.cget("text") == "Resume"
    assert widget.caption.get("1.0", "end-1c") == "Second sentence."


def test_replacement_session_does_not_show_old_caption(popup):
    widget, app = popup
    sync(widget, app)
    app.reader.sid = 2
    sync(widget, app)
    assert widget.caption.get("1.0", "end-1c") == "Preparing speech…"
    assert not bold_word(widget)
    app.reader_panel.sid = 2
    app.reader_panel.raw = "New session."
    sync(widget, app)
    assert widget.caption.get("1.0", "end-1c") == "New session."
    # Completion and failure both clear the active session.
    app.reader.sid = None
    sync(widget, app)
    assert not widget.win.winfo_viewable()


@pytest.mark.parametrize("position", ["top", "bottom"])
def test_popup_leaves_room_for_recording_badge(popup, position):
    widget, app = popup
    app.typing_config["indicator_position"] = position
    sync(widget, app)
    before = widget.win.winfo_y()
    app.badge._shown = True
    sync(widget, app)
    after = widget.win.winfo_y()
    assert after - before == (70 if position == "top" else -70)
    assert 0 <= after < after + widget.win.winfo_height() <= 720


def test_highlight_offsets_after_emoji(popup):
    widget, app = popup
    app.reader_panel.raw = "Hello 👋 world."
    app.reader_panel.word = 2
    sync(widget, app)
    assert bold_word(widget) == "world."
