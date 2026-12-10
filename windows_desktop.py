"""Native Unicode clipboard, foreground identity and global shortcuts."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import contextmanager
import os
import threading
import time


class KEYBOARD(C.Structure):
    _fields_ = [("key", W.WORD), ("scan", W.WORD), ("flags", W.DWORD),
                ("time", W.DWORD), ("extra", C.c_size_t)]


class MOUSE(C.Structure):
    _fields_ = [("x", W.LONG), ("y", W.LONG), ("data", W.DWORD),
                ("flags", W.DWORD), ("time", W.DWORD), ("extra", C.c_size_t)]


class INPUT_DATA(C.Union):
    _fields_ = [("keyboard", KEYBOARD), ("mouse", MOUSE)]


class INPUT(C.Structure):
    _fields_ = [("type", W.DWORD), ("data", INPUT_DATA)]


if os.name == "nt":
    user = C.WinDLL("user32", use_last_error=True)
    kernel = C.WinDLL("kernel32", use_last_error=True)
    for lib, specifications in [(user, [
        ("OpenClipboard", [W.HWND], W.BOOL), ("CloseClipboard", [], W.BOOL),
        ("EmptyClipboard", [], W.BOOL), ("IsClipboardFormatAvailable", [W.UINT], W.BOOL),
        ("GetClipboardData", [W.UINT], W.HANDLE), ("SetClipboardData", [W.UINT, W.HANDLE], W.HANDLE),
        ("GetClipboardSequenceNumber", [], W.DWORD), ("GetForegroundWindow", [], W.HWND),
        ("GetWindowThreadProcessId", [W.HWND, C.POINTER(W.DWORD)], W.DWORD),
        ("GetWindowTextW", [W.HWND, W.LPWSTR, C.c_int], C.c_int),
        ("GetClassNameW", [W.HWND, W.LPWSTR, C.c_int], C.c_int),
        ("GetParent", [W.HWND], W.HWND),
        ("GetWindowLongPtrW", [W.HWND, C.c_int], C.c_ssize_t),
        ("SetWindowLongPtrW", [W.HWND, C.c_int, C.c_ssize_t], C.c_ssize_t),
        ("GetAsyncKeyState", [C.c_int], W.SHORT),
        ("SendInput", [W.UINT, C.POINTER(INPUT), C.c_int], W.UINT),
        ("RegisterHotKey", [W.HWND, C.c_int, W.UINT, W.UINT], W.BOOL),
        ("UnregisterHotKey", [W.HWND, C.c_int], W.BOOL),
        ("GetMessageW", [C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT], W.BOOL),
        ("PeekMessageW", [C.POINTER(W.MSG), W.HWND, W.UINT, W.UINT, W.UINT], W.BOOL),
        ("PostThreadMessageW", [W.DWORD, W.UINT, W.WPARAM, W.LPARAM], W.BOOL),
        ("DestroyWindow", [W.HWND], W.BOOL),
        ("CreateWindowExW", [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int, C.c_int,
                             C.c_int, C.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID], W.HWND),
    ]), (kernel, [
        ("GlobalAlloc", [W.UINT, C.c_size_t], W.HANDLE), ("GlobalLock", [W.HANDLE], C.c_void_p),
        ("GlobalUnlock", [W.HANDLE], W.BOOL), ("GlobalFree", [W.HANDLE], W.HANDLE),
        ("GlobalSize", [W.HANDLE], C.c_size_t), ("GetCurrentThreadId", [], W.DWORD),
    ])]:
        for name, args, result in specifications:
            function = getattr(lib, name)
            function.argtypes, function.restype = args, result


@contextmanager
def clipboard():
    # A message-only window owns clipboard data without taking keyboard focus.
    owner = user.CreateWindowExW(0, "STATIC", "Voice Studio", 0, 0, 0, 0, 0, W.HWND(-3), None, None, None)
    if not owner:
        raise C.WinError(C.get_last_error())
    opened = False
    try:
        deadline = time.monotonic() + 0.75
        while not user.OpenClipboard(owner):
            if time.monotonic() >= deadline:
                raise TimeoutError("Clipboard busy")
            time.sleep(0.015)
        opened = True
        yield
    finally:
        if opened:
            user.CloseClipboard()
        user.DestroyWindow(owner)


def read_clipboard():
    try:
        with clipboard():
            if not user.IsClipboardFormatAvailable(13):
                return ""
            handle = user.GetClipboardData(13)
            pointer = kernel.GlobalLock(handle)
            if not pointer:
                return ""
            try:
                size = kernel.GlobalSize(handle)
                return C.string_at(pointer, size - size % 2).decode("utf-16-le", errors="replace").split("\0", 1)[0]
            finally:
                kernel.GlobalUnlock(handle)
    except (OSError, TimeoutError):
        return ""


def write_clipboard(text, expected_sequence=None):
    data = text.encode("utf-16-le") + b"\0\0"
    handle = kernel.GlobalAlloc(2, len(data))
    if not handle:
        return False
    transferred = False
    try:
        pointer = kernel.GlobalLock(handle)
        if not pointer:
            return False
        C.memmove(pointer, data, len(data))
        kernel.GlobalUnlock(handle)
        with clipboard():
            if expected_sequence is not None and user.GetClipboardSequenceNumber() != expected_sequence:
                return False
            transferred = bool(user.EmptyClipboard() and user.SetClipboardData(13, handle))
        return transferred
    except (OSError, TimeoutError):
        return False
    finally:
        if not transferred:
            kernel.GlobalFree(handle)


def passive_popup(window):
    window.update_idletasks()
    hwnd = user.GetParent(window.winfo_id()) or window.winfo_id()
    style = user.GetWindowLongPtrW(hwnd, -20)
    user.SetWindowLongPtrW(hwnd, -20, style | 0x08000000 | 0x80)  # NOACTIVATE | TOOLWINDOW


def foreground_identity():
    hwnd = user.GetForegroundWindow()
    pid = W.DWORD()
    user.GetWindowThreadProcessId(hwnd, C.byref(pid))
    if not hwnd or pid.value == os.getpid():
        return None
    title, class_name = C.create_unicode_buffer(2048), C.create_unicode_buffer(256)
    user.GetWindowTextW(hwnd, title, len(title))
    user.GetClassNameW(hwnd, class_name, len(class_name))
    return dict(hwnd=int(hwnd), pid=pid.value, title=title.value, **{"class": class_name.value})


def wait_released():
    deadline = time.monotonic() + 3
    while any(user.GetAsyncKeyState(key) & 0x8000 for key in (0x10, 0x11, 0x12, 0x5B, 0x5C)):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.01)
    return True


def shortcut(letter):
    if not wait_released():
        return False
    key = ord(letter.upper())
    events = (INPUT * 4)()
    for event, code, flags in zip(events, [0x11, key, key, 0x11], [0, 0, 2, 2]):
        event.type = 1
        event.data.keyboard = KEYBOARD(code, 0, flags, 0, 0)
    sent = user.SendInput(4, events, C.sizeof(INPUT))
    if 0 < sent < 4:
        cleanup = (INPUT * 2)(events[2], events[3])
        user.SendInput(2, cleanup, C.sizeof(INPUT))
    return sent == 4


def selected_text():
    # Leave the copied selection available; restoring only text would destroy
    # the user's other clipboard formats. A sequence change handles equal text.
    sequence = user.GetClipboardSequenceNumber()
    if not shortcut("c"):
        return ""
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        if user.GetClipboardSequenceNumber() != sequence:
            return read_clipboard()
        time.sleep(0.015)
    return ""


class WindowsHotkeys:
    bindings = {1: ("dictation", 0x20), 2: ("reader", ord("R")), 3: ("translation", ord("T"))}

    def __init__(self, callback, on_error):
        self.callback, self.on_error = callback, on_error
        self.thread_id = None
        self.stopped = threading.Event()
        self.ready = threading.Event()
        self.conflicts = set()

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        self.ready.wait(3)

    def run(self):
        self.thread_id = kernel.GetCurrentThreadId()
        message = W.MSG()
        user.PeekMessageW(C.byref(message), None, 0, 0, 0)
        registered = []
        try:
            for identifier, (action, key) in self.bindings.items():
                if user.RegisterHotKey(None, identifier, 0x4003, key):
                    registered.append(identifier)
                else:
                    self.conflicts.add(action)
                    self.on_error(f"The {action} shortcut is already in use. Use the buttons in Voice Studio.")
            self.ready.set()
            while not self.stopped.is_set() and user.GetMessageW(C.byref(message), None, 0, 0) > 0:
                if message.message == 0x312 and message.wParam in self.bindings:
                    action = self.bindings[message.wParam][0]
                    if wait_released() and not self.stopped.is_set():
                        self.callback(action)
        finally:
            for identifier in registered:
                user.UnregisterHotKey(None, identifier)
            self.thread_id = None

    def stop(self):
        self.stopped.set()
        if self.thread_id:
            user.PostThreadMessageW(self.thread_id, 0x12, 0, 0)
