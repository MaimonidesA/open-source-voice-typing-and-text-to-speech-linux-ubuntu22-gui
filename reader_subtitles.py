"""A focus-free subtitle popup driven by the Reader's playback position."""

from __future__ import annotations

import time
import tkinter as tk
import desktop_runtime as desktop
from typing import Any, Callable

from studio_widgets import FlatButton, MUTED, READ, SURFACE, SURFACE_3, TEXT, WORD_BG, label
from subtitle_text import subtitle_for_word


class ReaderSubtitlePopup:
    WIDTH = 780
    HEIGHT = 172

    def __init__(self, app: Any, monitor_geometry: Callable[..., tuple[int, int, int, int]]) -> None:
        self.app = app
        self._monitor_geometry = monitor_geometry
        self.win = tk.Toplevel(app.root, name="reader_subtitles")
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.configure(bg=SURFACE, highlightthickness=1, highlightbackground=SURFACE_3)
        try:
            self.win.attributes("-topmost", True)
            self.win.attributes("-alpha", 0.97)
        except tk.TclError:
            pass
        self._shown = False
        self._render_key: tuple[Any, ...] | None = None
        self._layout_key: tuple[Any, ...] | None = None
        self._next_place_at = 0.0
        self._paused: bool | None = None

        header = tk.Frame(self.win, bg=SURFACE, padx=16, pady=10)
        header.pack(fill="x")
        self.status = label(header, "Reading", font=app.fonts.small_bold, fg=READ)
        self.status.pack(side="left")
        self.stop_button = FlatButton(header, "Stop", self.stop, font=app.fonts.body_bold, padx=12, pady=4)
        self.stop_button.pack(side="right")
        self.pause_button = FlatButton(header, "Pause", self.pause_resume, variant="success",
                                       font=app.fonts.body_bold, padx=12, pady=4)
        self.pause_button.pack(side="right", padx=(0, 8))
        self.caption = tk.Text(
            self.win, height=3, wrap="word", bg=SURFACE, fg=TEXT,
            font=(app.fonts.family, 18), relief="flat", bd=0,
            padx=22, pady=4, spacing1=2, spacing2=4,
            highlightthickness=0, cursor="arrow", takefocus=False, exportselection=False,
        )
        self.caption.pack(fill="both", expand=True, pady=(0, 12))
        if desktop.WINDOWS:
            from windows_desktop import passive_popup
            passive_popup(self.win)
        self.caption.tag_configure("sentence", justify="center")
        self.caption.tag_configure("word", font=(app.fonts.family, 18, "bold"),
                                   foreground="#ffffff", background=WORD_BG)
        self.caption.configure(state="disabled")
        # Text's normal mouse binding sets keyboard focus even when disabled.
        self.caption.bind("<Button-1>", lambda _e: "break")

    def hide(self) -> None:
        if self._shown:
            self.win.withdraw()
            self._shown = False

    def stop(self) -> None:
        self.app.reader.stop()
        self.hide()

    def pause_resume(self) -> None:
        self.app.reader.pause_or_resume()
        self.sync()

    def _place(self) -> None:
        badge = self.app.badge
        position = str(self.app.typing_config.get("indicator_position", "bottom"))
        layout_key = (position, badge._shown)
        now = time.monotonic()
        if self._shown and layout_key == self._layout_key and now < self._next_place_at:
            return
        x, y, width, height = self._monitor_geometry(self.app.root)
        popup_width = min(self.WIDTH, max(1, width - 48))
        popup_height = min(self.HEIGHT, max(1, height - 48))
        gap = badge.HEIGHT + 12 if badge._shown else 0
        px = x + (width - popup_width) // 2
        py = y + 64 + gap if position == "top" else y + height - popup_height - 72 - gap
        py = max(y + 12, min(py, y + height - popup_height - 12))
        self.win.geometry(f"{popup_width}x{popup_height}{px:+d}{py:+d}")
        self._layout_key = layout_key
        self._next_place_at = now + 2.0

    def sync(self) -> None:
        reader = self.app.reader
        sid = reader.active_session_id()
        if sid is None or not bool(self.app.reading_config.get("reader_subtitles_enabled", True)):
            self.hide()
            return
        paused = reader.is_paused()
        if paused != self._paused:
            self.status.configure(text="Paused" if paused else "Reading", fg=MUTED if paused else READ)
            self.pause_button.configure(text="Resume" if paused else "Pause")
            self._paused = paused

        raw, word_index = self.app.reader_panel.subtitle_passage(sid)
        highlight = bool(self.app.reading_config.get("highlight_words_enabled", False))
        render_key = (sid, raw, word_index, highlight)
        if render_key != self._render_key:
            sentence, span = subtitle_for_word(raw, word_index)
            self.caption.configure(state="normal")
            self.caption.delete("1.0", "end")
            self.caption.insert("1.0", sentence or "Preparing speech…", "sentence")
            if span is not None:
                start, end = (f"1.0 + {offset} chars" for offset in span)
                if highlight:
                    self.caption.tag_add("word", start, end)
                # Long sentences can exceed three lines; keep the spoken word
                # visible even when word highlighting has been turned off.
                self.caption.see(start)
            self.caption.configure(state="disabled")
            self._render_key = render_key

        self._place()
        if not self._shown:
            self.win.deiconify()
            self.win.lift()
            self._shown = True
