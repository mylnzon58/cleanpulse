"""X11 EWMH window flags bridge for true desktop gadget behavior (Always-On-Top, Sticky, Skip-Taskbar)."""

from __future__ import annotations

import ctypes
from ctypes import c_int, c_long, c_uint, c_ulong, c_void_p

import gi

gi.require_version("Gdk", "4.0")
from gi.repository import Gdk

try:
    gi.require_version("GdkX11", "4.0")
    from gi.repository import GdkX11
except Exception:
    GdkX11 = None

_NET_WM_STATE_REMOVE = 0
_NET_WM_STATE_ADD = 1
_CLIENT_MESSAGE = 33
_SUBSTRUCTURE_REDIRECT = 1 << 20
_SUBSTRUCTURE_NOTIFY = 1 << 19


class _XClientMessageData(ctypes.Union):
    _fields_ = [("l", c_long * 5)]


class _XClientMessageEvent(ctypes.Structure):
    _fields_ = [
        ("type", c_int),
        ("serial", c_ulong),
        ("send_event", c_int),
        ("display", c_void_p),
        ("window", c_ulong),
        ("message_type", c_ulong),
        ("format", c_int),
        ("data", _XClientMessageData),
    ]


class FloatingBridge:
    """Applies EWMH gadget states (`_NET_WM_STATE_ABOVE`, `STICKY`, `SKIP_TASKBAR`) safely via libX11."""

    def __init__(self) -> None:
        self._xlib = None
        try:
            xlib = ctypes.cdll.LoadLibrary("libX11.so.6")
            xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
            xlib.XOpenDisplay.restype = c_void_p
            xlib.XDefaultRootWindow.argtypes = [c_void_p]
            xlib.XDefaultRootWindow.restype = c_ulong
            xlib.XInternAtom.argtypes = [c_void_p, ctypes.c_char_p, c_int]
            xlib.XInternAtom.restype = c_ulong
            xlib.XSendEvent.argtypes = [c_void_p, c_ulong, c_int, c_long, c_void_p]
            xlib.XSendEvent.restype = c_int
            xlib.XMoveWindow.argtypes = [c_void_p, c_ulong, c_int, c_int]
            xlib.XMoveWindow.restype = c_int
            xlib.XFlush.argtypes = [c_void_p]
            xlib.XCloseDisplay.argtypes = [c_void_p]
            self._xlib = xlib
        except Exception:
            self._xlib = None

    def _xid_for(self, window) -> int | None:
        if self._xlib is None or GdkX11 is None:
            return None
        surface = window.get_surface()
        if surface is None or not isinstance(surface, GdkX11.X11Surface):
            return None
        try:
            return int(surface.get_xid())
        except Exception:
            return None

    def _set_wm_states(self, xid: int, atoms: list[bytes], enable: bool) -> bool:
        if self._xlib is None:
            return False
        dpy = self._xlib.XOpenDisplay(None)
        if not dpy:
            return False
        try:
            root = self._xlib.XDefaultRootWindow(dpy)
            wm_state = self._xlib.XInternAtom(dpy, b"_NET_WM_STATE", 0)
            action = _NET_WM_STATE_ADD if enable else _NET_WM_STATE_REMOVE
            for name in atoms:
                atom = self._xlib.XInternAtom(dpy, name, 0)
                ev = _XClientMessageEvent()
                ev.type = _CLIENT_MESSAGE
                ev.window = xid
                ev.message_type = wm_state
                ev.format = 32
                ev.data.l[0] = action
                ev.data.l[1] = atom
                ev.data.l[2] = 0
                ev.data.l[3] = 1  # normal application source
                ev.data.l[4] = 0
                self._xlib.XSendEvent(
                    dpy,
                    root,
                    0,
                    _SUBSTRUCTURE_REDIRECT | _SUBSTRUCTURE_NOTIFY,
                    ctypes.byref(ev),
                )
            self._xlib.XFlush(dpy)
            return True
        finally:
            self._xlib.XCloseDisplay(dpy)

    def apply_gadget_mode(self, window, always_on_top: bool = True, skip_taskbar: bool = True) -> bool:
        xid = self._xid_for(window)
        if xid is None:
            return False
        self._set_wm_states(xid, [b"_NET_WM_STATE_ABOVE"], always_on_top)
        self._set_wm_states(xid, [b"_NET_WM_STATE_STICKY"], True)
        self._set_wm_states(xid, [b"_NET_WM_STATE_SKIP_TASKBAR", b"_NET_WM_STATE_SKIP_PAGER"], skip_taskbar)
        return True

    def set_always_on_top(self, window, enabled: bool) -> bool:
        xid = self._xid_for(window)
        if xid is None:
            return False
        return self._set_wm_states(xid, [b"_NET_WM_STATE_ABOVE"], enabled)

    def position_top_right(self, window, margin_right: int = 24, margin_top: int = 44) -> bool:
        xid = self._xid_for(window)
        if xid is None or self._xlib is None:
            return False
        disp = Gdk.Display.get_default()
        if disp is None:
            return False
        mons = disp.get_monitors()
        if mons.get_n_items() == 0:
            return False
        geom = mons.get_item(0).get_geometry()
        win_w = max(380, window.get_width() or 410)
        tx = max(geom.x + 12, geom.x + geom.width - win_w - margin_right)
        ty = geom.y + margin_top
        dpy = self._xlib.XOpenDisplay(None)
        if not dpy:
            return False
        try:
            self._xlib.XMoveWindow(dpy, xid, int(tx), int(ty))
            self._xlib.XFlush(dpy)
            return True
        finally:
            self._xlib.XCloseDisplay(dpy)

