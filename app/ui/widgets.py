"""Reusable NetCheck UI building blocks (pure Kivy, no extra dependencies).

Rules used everywhere in this file:
  * dp() is applied exactly once, when a widget is created.
  * Text heights come from the rendered texture, so nothing is ever clipped.
  * Anything tappable uses ButtonBehavior on a real layout/widget, so children
    are laid out correctly (the old nav was a Button holding children, which
    Kivy never lays out -> everything piled up in the bottom-left corner).
"""
import math

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, Line, Mesh, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.widget import Widget


# --------------------------------------------------------------------------
# theme holder
# --------------------------------------------------------------------------
class Theme:
    colors = {}
    mode = "light"


def set_theme(colors, mode):
    Theme.colors = colors
    Theme.mode = mode


def C(name, alpha=None):
    """Colour by token name (or pass an RGBA tuple straight through)."""
    c = Theme.colors[name] if isinstance(name, str) else tuple(name)
    if alpha is not None:
        c = (c[0], c[1], c[2], alpha)
    return c


def mid(w):
    """Centre of a widget computed from x/y/size.

    NOTE: never read .center/.center_x/.top/.right inside a pos/size callback -
    Kivy caches those alias properties and they still hold the OLD value there.
    """
    return w.x + w.width / 2.0, w.y + w.height / 2.0


def lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))


# --------------------------------------------------------------------------
# gradient textures (cached, re-blitted if the GL context is lost on Android)
# --------------------------------------------------------------------------
_GRAD_CACHE = {}


def gradient_texture(c1, c2, n=32):
    """Diagonal gradient: c1 top-left -> c2 bottom-right."""
    key = (tuple(c1), tuple(c2), n)
    tex = _GRAD_CACHE.get(key)
    if tex is not None:
        return tex
    buf = bytearray()
    for y in range(n):                      # texture row 0 is the bottom
        for x in range(n):
            t = (x + (n - 1 - y)) / (2.0 * (n - 1))
            r, g, b, a = lerp(c1, c2, t)
            buf += bytes((int(r * 255), int(g * 255), int(b * 255), int(a * 255)))
    data = bytes(buf)
    tex = Texture.create(size=(n, n), colorfmt="rgba")
    tex.mag_filter = tex.min_filter = "linear"
    tex.wrap = "clamp_to_edge"

    def fill(t, _d=data):
        t.blit_buffer(_d, colorfmt="rgba", bufferfmt="ubyte")

    fill(tex)
    tex.add_reload_observer(fill)
    _GRAD_CACHE[key] = tex
    return tex


_FADE = {}


def fade_texture():
    """1x2 white texture: opaque on top, transparent at the bottom (chart fills)."""
    tex = _FADE.get("t")
    if tex is None:
        data = bytes([255, 255, 255, 0, 255, 255, 255, 255])  # row0 = bottom
        tex = Texture.create(size=(1, 2), colorfmt="rgba")
        tex.mag_filter = tex.min_filter = "linear"
        tex.wrap = "clamp_to_edge"

        def fill(t, _d=data):
            t.blit_buffer(_d, colorfmt="rgba", bufferfmt="ubyte")

        fill(tex)
        tex.add_reload_observer(fill)
        _FADE["t"] = tex
    return tex


# --------------------------------------------------------------------------
# geometry helpers
# --------------------------------------------------------------------------
def arc_pts(cx, cy, r, a0, a1, n=40):
    """Points on an arc. Angles in degrees, counter-clockwise from +x."""
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def smooth(points, sub=6):
    """Catmull-Rom smoothing of [(x, y), ...] -> flat [x, y, ...]."""
    if len(points) < 3:
        return [v for p in points for v in p]
    out = []
    pts = [points[0]] + list(points) + [points[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(sub):
            t = s / sub
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out += [x, y]
    out += [points[-1][0], points[-1][1]]
    return out


# --------------------------------------------------------------------------
# icons (vector, drawn on canvas -> no font glyph dependency)
# --------------------------------------------------------------------------
def _wave():
    return [(-0.9 + 1.8 * i / 24.0, 0.42 * math.sin(i / 24.0 * math.pi * 3)) for i in range(25)]


def _pairs(flat):
    return [(flat[i], flat[i + 1]) for i in range(0, len(flat), 2)]


ICONS = {
    "speed": [("arc", 0, -0.1, 0.95, -30, 210), ("line", [(0, -0.1), (0.52, 0.42)]), ("dot", 0, -0.1, 0.13)],
    "chart": [("line", [(-0.85, 0.85), (-0.85, -0.85), (0.85, -0.85)]),
              ("line", [(-0.55, -0.35), (-0.15, 0.15), (0.15, -0.15), (0.65, 0.5)])],
    "settings": [("line", [(-0.9, 0.55), (-0.47, 0.55)]), ("line", [(-0.03, 0.55), (0.9, 0.55)]), ("circle", -0.25, 0.55, 0.2),
                 ("line", [(-0.9, 0), (0.23, 0)]), ("line", [(0.67, 0), (0.9, 0)]), ("circle", 0.45, 0, 0.2),
                 ("line", [(-0.9, -0.55), (-0.62, -0.55)]), ("line", [(-0.18, -0.55), (0.9, -0.55)]), ("circle", -0.4, -0.55, 0.2)],
    "download": [("line", [(0, 0.85), (0, -0.45)]), ("line", [(-0.45, 0.0), (0, -0.5), (0.45, 0.0)]), ("line", [(-0.8, -0.9), (0.8, -0.9)])],
    "upload": [("line", [(0, -0.55), (0, 0.8)]), ("line", [(-0.45, 0.35), (0, 0.85), (0.45, 0.35)]), ("line", [(-0.8, -0.9), (0.8, -0.9)])],
    "ping": [("line", [(0.2, 0.95), (-0.5, -0.1), (0.0, -0.1), (-0.2, -0.95), (0.5, 0.12), (0.0, 0.12), (0.2, 0.95)])],
    "jitter": [("line", _wave())],
    "contrast": [("circle", 0, 0, 0.85), ("fill", [(0, 0)] + _pairs(arc_pts(0, 0, 0.85, 90, 270, 24)))],
    "repeat": [("arc", 0, 0, 0.75, 20, 320), ("line", [(0.42, 0.62), (0.72, 0.34), (0.95, 0.68)])],
    "shield": [("line", [(0, 0.95), (0.8, 0.62), (0.75, -0.2), (0, -0.95), (-0.75, -0.2), (-0.8, 0.62), (0, 0.95)]),
               ("line", [(-0.32, 0.0), (-0.05, -0.28), (0.38, 0.25)])],
    "info": [("circle", 0, 0, 0.85), ("line", [(0, -0.05), (0, -0.45)]), ("dot", 0, 0.38, 0.09)],
    "trash": [("line", [(-0.8, 0.55), (0.8, 0.55)]), ("line", [(-0.3, 0.55), (-0.3, 0.82), (0.3, 0.82), (0.3, 0.55)]),
              ("line", [(-0.6, 0.55), (-0.5, -0.85), (0.5, -0.85), (0.6, 0.55)]),
              ("line", [(-0.2, 0.2), (-0.2, -0.5)]), ("line", [(0.2, 0.2), (0.2, -0.5)])],
    "check": [("line", [(-0.7, 0.0), (-0.2, -0.5), (0.75, 0.5)])],
    "alert": [("line", [(0, 0.85), (0.9, -0.7), (-0.9, -0.7), (0, 0.85)]), ("line", [(0, 0.25), (0, -0.2)]), ("dot", 0, -0.45, 0.07)],
    "clock": [("circle", 0, 0, 0.85), ("line", [(0, 0.5), (0, 0), (0.38, -0.2)])],
    "back": [("line", [(0.3, 0.7), (-0.35, 0), (0.3, -0.7)])],
    "menu": [("line", [(-0.8, 0.5), (0.8, 0.5)]), ("line", [(-0.8, 0), (0.8, 0)]), ("line", [(-0.8, -0.5), (0.8, -0.5)])],
    "wifi": [("arc", 0, -0.55, 0.45, 50, 130), ("arc", 0, -0.55, 0.9, 50, 130), ("arc", 0, -0.55, 1.35, 50, 130), ("dot", 0, -0.55, 0.1)],
    "data": [("circle", 0, 0, 0.85), ("line", [(-0.45, -0.1), (-0.1, 0.3), (0.12, -0.12), (0.5, 0.4)])],
    "bolt": [("line", [(0.2, 0.95), (-0.5, -0.1), (0.0, -0.1), (-0.2, -0.95), (0.5, 0.12), (0.0, 0.12), (0.2, 0.95)])],
}


class Icon(Widget):
    name = StringProperty("")
    tint = ListProperty([0, 0, 0, 1])
    stroke = NumericProperty(0)

    def __init__(self, name, tint="text", size_dp=22, stroke=0, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(size_dp), dp(size_dp)))
        super().__init__(**kw)
        self.name = name
        self.tint = list(C(tint))
        self.stroke = stroke
        self.bind(pos=self._draw, size=self._draw, tint=self._draw, name=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        ops = ICONS.get(self.name)
        if not ops or self.width < 2:
            return
        cx, cy = mid(self)
        s = min(self.width, self.height) / 2.0 * 0.82
        w = self.stroke or max(dp(1.3), s * 0.13)

        def P(u, v):
            return cx + u * s, cy + v * s

        with self.canvas:
            Color(*self.tint)
            for op in ops:
                k = op[0]
                if k == "line":
                    pts = []
                    for u, v in op[1]:
                        pts += list(P(u, v))
                    Line(points=pts, width=w, cap="round", joint="round")
                elif k == "arc":
                    _, u, v, r, a0, a1 = op
                    x, y = P(u, v)
                    Line(points=arc_pts(x, y, r * s, a0, a1, 28), width=w, cap="round", joint="round")
                elif k == "circle":
                    _, u, v, r = op
                    x, y = P(u, v)
                    Line(points=arc_pts(x, y, r * s, 0, 360, 36), width=w, cap="round", joint="round")
                elif k == "dot":
                    _, u, v, r = op
                    x, y = P(u, v)
                    Ellipse(pos=(x - r * s, y - r * s), size=(2 * r * s, 2 * r * s))
                elif k == "fill":
                    verts = []
                    for u, v in op[1]:
                        x, y = P(u, v)
                        verts += [x, y, 0, 0]
                    Mesh(vertices=verts, indices=list(range(len(verts) // 4)), mode="triangle_fan")


# --------------------------------------------------------------------------
# text
# --------------------------------------------------------------------------
class Text(Label):
    """Label that wraps to its width and grows to fit its text (never clips)."""

    def __init__(self, text="", size=14, color="text", bold=False, halign="left", **kw):
        self._fs = sp(size)
        kw.setdefault("size_hint_y", None)
        super().__init__(text=str(text), markup=True, font_size=self._fs, color=C(color),
                         bold=bold, halign=halign, valign="middle", **kw)
        self.height = self._fs * 1.3
        self.bind(width=self._wrap, texture_size=self._fit)

    def _wrap(self, *_):
        self.text_size = (max(self.width, 1), None)

    def _fit(self, *_):
        self.height = max(self.texture_size[1], self._fs * 1.25)


def spacer(h=8):
    return Widget(size_hint_y=None, height=dp(h))


# --------------------------------------------------------------------------
# cards
# --------------------------------------------------------------------------
class Card(BoxLayout):
    """Rounded surface with soft shadow. Optional diagonal gradient."""

    def __init__(self, tone="surface", radius=22, pad=16, spacing=8, shadow=True, gradient=None,
                 auto=True, orientation="vertical", **kw):
        padding = [dp(p) for p in pad] if isinstance(pad, (list, tuple)) else dp(pad)
        super().__init__(orientation=orientation, size_hint_y=None, padding=padding, spacing=dp(spacing), **kw)
        self._r = dp(radius)
        self._shadows = []
        with self.canvas.before:
            if shadow and Theme.colors.get("shadow_alpha", 0):
                for grow, drop, alpha in ((dp(7), dp(5), 0.018), (dp(4), dp(3.5), 0.028), (dp(1.5), dp(2), 0.04)):
                    col = Color(*C("shadow", alpha))
                    rr = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._r + grow])
                    self._shadows.append((rr, grow, drop))
            if gradient:
                Color(1, 1, 1, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._r],
                                            texture=gradient_texture(C(gradient[0]), C(gradient[1])))
            else:
                Color(*C(tone))
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._r])
            if not Theme.colors.get("shadow_alpha", 0) and not gradient:
                Color(*C("line"))
                self._edge = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self._r), width=dp(1))
            else:
                self._edge = None
        self.bind(pos=self._upd, size=self._upd)
        if auto:
            self.bind(minimum_height=self.setter("height"))

    def _upd(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        for rr, grow, drop in self._shadows:
            rr.pos = (self.x - grow, self.y - grow - drop + grow * 0.0)
            rr.size = (self.width + 2 * grow, self.height + 2 * grow)
        if self._edge is not None:
            self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, self._r)


class Bubble(Widget):
    """Round (or soft-square) icon holder."""

    def __init__(self, icon, bg="soft", fg="accent", size_dp=40, square=False, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(size_dp), dp(size_dp)))
        super().__init__(**kw)
        self._square = square
        with self.canvas.before:
            self._col = Color(*C(bg))
            self._shape = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(size_dp) * (0.3 if square else 0.5)])
        self._icon = Icon(icon, fg, size_dp=size_dp * 0.52)
        self.add_widget(self._icon)
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *_):
        self._shape.pos, self._shape.size = self.pos, self.size
        self._shape.radius = [self.width * (0.3 if self._square else 0.5)]
        self._icon.center = mid(self)


class Dot(Widget):
    def __init__(self, color="green", size_dp=8, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(size_dp), dp(size_dp)))
        super().__init__(**kw)
        with self.canvas:
            self._c = Color(*C(color))
            self._e = Ellipse(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)

    def set_color(self, color):
        self._c.rgba = C(color)

    def _upd(self, *_):
        self._e.pos, self._e.size = self.pos, self.size


# --------------------------------------------------------------------------
# buttons
# --------------------------------------------------------------------------
class PillButton(ButtonBehavior, Label):
    """kind: primary (gradient) | soft | danger (red text) | red (solid) | dark"""

    def __init__(self, text, on_tap=None, kind="primary", height=56, icon=None, radius=None, size=15, **kw):
        kw.setdefault("size_hint_y", None)
        super().__init__(text=text, bold=True, font_size=sp(size), height=dp(height), **kw)
        self.kind = kind
        self._rad = dp(radius if radius is not None else height / 2.0)
        self.color = C("on_accent") if kind in ("primary", "dark", "red") else (C("red") if kind == "danger" else C("text"))
        self._icon = Icon(icon, self.color, size_dp=20) if icon else None
        if self._icon:
            self.add_widget(self._icon)
        with self.canvas.before:
            if kind == "primary":
                Color(1, 1, 1, 1)
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._rad],
                                            texture=gradient_texture(C("accent2"), C("accent_dark")))
            else:
                Color(*C({"soft": "surface2", "danger": "surface2", "dark": "nav", "red": "red"}[kind]))
                self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._rad])
            self._veil = Color(0, 0, 0, 0)
            self._veil_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._rad])
        self.bind(pos=self._upd, size=self._upd, state=self._state, disabled=self._state, texture_size=self._upd)
        if on_tap:
            self.bind(on_release=lambda *_: on_tap())

    def _upd(self, *_):
        for r in (self._bg, self._veil_rect):
            r.pos, r.size = self.pos, self.size
        if self._icon:
            gap = dp(8)
            mx, my = mid(self)
            self._icon.center = (0, my)
            self._icon.x = mx - self.texture_size[0] / 2.0 - gap - self._icon.width

    def _state(self, *_):
        if self.disabled:
            self._veil.rgba = (0.5, 0.5, 0.55, 0.45) if Theme.mode == "light" else (0, 0, 0, 0.45)
        else:
            self._veil.rgba = (0, 0, 0, 0.14) if self.state == "down" else (0, 0, 0, 0)

    def set_text(self, text):
        self.text = text


class RoundButton(ButtonBehavior, Widget):
    """Round white icon button used in headers."""

    def __init__(self, icon, on_tap=None, size_dp=44, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(size_dp), dp(size_dp)))
        super().__init__(**kw)
        with self.canvas.before:
            if Theme.colors.get("shadow_alpha", 0):
                Color(*C("shadow", 0.05))
                self._sh = Ellipse(pos=self.pos, size=self.size)
            else:
                self._sh = None
            Color(*C("surface"))
            self._bg = Ellipse(pos=self.pos, size=self.size)
            self._veil = Color(0, 0, 0, 0)
            self._vr = Ellipse(pos=self.pos, size=self.size)
        self._icon = Icon(icon, "text", size_dp=size_dp * 0.5)
        self.add_widget(self._icon)
        self.bind(pos=self._upd, size=self._upd, state=self._state)
        if on_tap:
            self.bind(on_release=lambda *_: on_tap())

    def _upd(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        self._vr.pos, self._vr.size = self.pos, self.size
        if self._sh is not None:
            g = dp(2)
            self._sh.pos = (self.x - g, self.y - g - dp(1.5))
            self._sh.size = (self.width + 2 * g, self.height + 2 * g)
        self._icon.center = mid(self)

    def _state(self, *_):
        self._veil.rgba = (0, 0, 0, 0.08) if self.state == "down" else (0, 0, 0, 0)


class Toggle(ButtonBehavior, Widget):
    active = BooleanProperty(False)
    t = NumericProperty(0)

    def __init__(self, active=False, on_change=None, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(52), dp(30)))
        super().__init__(**kw)
        self.active = active
        self.t = 1.0 if active else 0.0
        self._cb = on_change
        self.bind(pos=self._draw, size=self._draw, t=self._draw)
        self.bind(on_release=self._flip)
        self._draw()

    def _flip(self, *_):
        self.active = not self.active
        Animation.cancel_all(self, "t")
        Animation(t=1.0 if self.active else 0.0, duration=0.16).start(self)
        if self._cb:
            self._cb(self.active)

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*lerp(C("line") if Theme.mode == "light" else C("surface2"), C("accent"), self.t))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[self.height / 2.0])
            Color(1, 1, 1, 1)
            m = dp(3)
            d = self.height - 2 * m
            x = self.x + m + (self.width - 2 * m - d) * self.t
            Ellipse(pos=(x, self.y + m), size=(d, d))


class Segmented(BoxLayout):
    index = NumericProperty(0)
    ind_x = NumericProperty(0)

    def __init__(self, options, index=0, on_change=None, height=46, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(height), padding=dp(4), spacing=0, **kw)
        self._cb = on_change
        self._pad = dp(4)
        self.options = list(options)
        self.index = index
        with self.canvas.before:
            Color(*C("surface"))
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(height) / 2.0])
            if not Theme.colors.get("shadow_alpha", 0):
                Color(*C("line"))
                self._edge = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(height) / 2.0), width=dp(1))
            else:
                self._edge = None
            Color(*C("seg_sel"))
            self._sel = RoundedRectangle(pos=self.pos, size=(0, 0), radius=[dp(height) / 2.0])
        self._items = []
        for i, name in enumerate(self.options):
            lab = _SegItem(text=name, font_size=sp(13), bold=True, color=C("muted"))
            lab.bind(on_release=lambda _w, i=i: self.select(i))
            self._items.append(lab)
            self.add_widget(lab)
        self.bind(pos=self._layout, size=self._layout, ind_x=self._paint)
        self._paint_labels()
        Clock.schedule_once(lambda dt: self._layout(), 0)

    def _target(self):
        n = max(len(self.options), 1)
        return self.x + self._pad + (self.width - 2 * self._pad) / n * self.index

    def _layout(self, *_):
        self.ind_x = self._target()
        self._paint()

    def _paint(self, *_):
        n = max(len(self.options), 1)
        w = (self.width - 2 * self._pad) / n
        self._bg.pos, self._bg.size = self.pos, self.size
        if self._edge is not None:
            self._edge.rounded_rectangle = (self.x, self.y, self.width, self.height, self.height / 2.0)
        self._sel.pos = (self.ind_x, self.y + self._pad)
        self._sel.size = (w, self.height - 2 * self._pad)

    def _paint_labels(self):
        for i, lab in enumerate(self._items):
            lab.color = C("on_accent") if i == self.index else C("muted")

    def select(self, i, notify=True):
        if i == self.index:
            return
        self.index = i
        self._paint_labels()
        Animation.cancel_all(self, "ind_x")
        Animation(ind_x=self._target(), duration=0.2, t="out_cubic").start(self)
        if notify and self._cb:
            self._cb(i, self.options[i])


class _SegItem(ButtonBehavior, Label):
    pass


# --------------------------------------------------------------------------
# header / nav
# --------------------------------------------------------------------------
class Header(BoxLayout):
    def __init__(self, title, subtitle="", left=None, right=None, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(64), spacing=dp(8),
                         padding=[dp(20), dp(8), dp(20), dp(8)], **kw)

        def slot(spec):
            box = AnchorLayout(size_hint=(None, 1), width=dp(44))
            if spec:
                box.add_widget(RoundButton(spec[0], spec[1]))
            return box

        self.add_widget(slot(left))
        mid = BoxLayout(orientation="vertical", spacing=dp(1))
        self.title = Text(title, 18, bold=True, halign="center")
        self.sub = Text(subtitle, 12, "accent", halign="center")
        mid.add_widget(Widget())
        mid.add_widget(self.title)
        if subtitle is not None:
            mid.add_widget(self.sub)
        mid.add_widget(Widget())
        self.add_widget(mid)
        self.add_widget(slot(right))

    def set_subtitle(self, text, color="accent"):
        self.sub.text = text
        self.sub.color = C(color)


class NavItem(ButtonBehavior, Widget):
    def __init__(self, icon, **kw):
        kw.setdefault("size_hint", (None, None))
        kw.setdefault("size", (dp(54), dp(54)))
        super().__init__(**kw)
        with self.canvas.before:
            self._c = Color(*C("nav_btn"))
            self._e = Ellipse(pos=self.pos, size=self.size)
        self.icon = Icon(icon, "nav_icon", size_dp=26)
        self.add_widget(self.icon)
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *_):
        self._e.pos, self._e.size = self.pos, self.size
        self.icon.center = mid(self)

    def set_selected(self, sel):
        self.icon.tint = list(C("on_accent") if sel else C("nav_icon"))
        self._c.rgba = (0, 0, 0, 0) if sel else C("nav_btn")


class NavBar(AnchorLayout):
    """Floating dark pill with round icon buttons and an animated blue selector."""
    ind_x = NumericProperty(0)

    def __init__(self, tabs, on_select, bottom_pad=14, **kw):
        super().__init__(anchor_x="center", anchor_y="center", size_hint_y=None,
                         height=dp(88 + bottom_pad), padding=[0, dp(6), 0, dp(bottom_pad)], **kw)
        self._tabs = [t[0] for t in tabs]
        self._on_select = on_select
        n = len(tabs)
        item, gap, pad = dp(54), dp(18), dp(9)
        self.pill = BoxLayout(orientation="horizontal", size_hint=(None, None), spacing=gap, padding=pad,
                              size=(n * item + (n - 1) * gap + 2 * pad, item + 2 * pad))
        with self.pill.canvas.before:
            Color(*C("nav"))
            self._pbg = RoundedRectangle(pos=self.pill.pos, size=self.pill.size, radius=[self.pill.height / 2.0])
            Color(1, 1, 1, 1)
            self._sel = Ellipse(pos=self.pill.pos, size=(item, item),
                                texture=gradient_texture(C("accent2"), C("accent_dark")))
        self.items = {}
        for name, icon in tabs:
            it = NavItem(icon)
            it.bind(on_release=lambda _w, nme=name: self._tap(nme))
            self.items[name] = it
            self.pill.add_widget(it)
        self.add_widget(self.pill)
        self.current = self._tabs[0]
        self.pill.bind(pos=self._layout, size=self._layout)
        self.bind(ind_x=self._paint)
        self.set_current(self.current, animate=False)

    def set_bottom_inset(self, px):
        """Extra space (in pixels) for the Android gesture / navigation bar."""
        self.padding = [0, dp(6), 0, dp(14) + px]
        self.height = dp(88 + 14) + px

    def _tap(self, name):
        if name != self.current:
            self._on_select(name)

    def _item_x(self, name):
        return self.items[name].x

    def _layout(self, *_):
        self._pbg.pos, self._pbg.size = self.pill.pos, self.pill.size
        self._pbg.radius = [self.pill.height / 2.0]
        Clock.schedule_once(lambda dt: self._snap(), 0)

    def _snap(self):
        self.ind_x = self._item_x(self.current)
        self._paint()

    def _paint(self, *_):
        it = self.items[self.current]
        self._sel.pos = (self.ind_x, it.y)

    def set_current(self, name, animate=True):
        self.current = name
        for n, it in self.items.items():
            it.set_selected(n == name)
        if animate:
            Animation.cancel_all(self, "ind_x")
            Animation(ind_x=self._item_x(name), duration=0.22, t="out_cubic").start(self)
        else:
            Clock.schedule_once(lambda dt: self._snap(), 0)


# --------------------------------------------------------------------------
# toast + dialog
# --------------------------------------------------------------------------
class Toast(BoxLayout):
    def __init__(self, message, **kw):
        super().__init__(size_hint=(None, None), **kw)
        lab = Label(text=str(message), font_size=sp(13), color=C("on_accent"), size_hint=(None, None))
        lab.texture_update()
        lab.size = lab.texture_size
        self.add_widget(lab)
        self.padding = [dp(18), dp(12)]
        self.size = (lab.width + dp(36), lab.height + dp(24))
        with self.canvas.before:
            Color(*C("nav"))
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(18)])
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size


def confirm_dialog(title, body, ok_text, on_ok, danger=True):
    view = ModalView(size_hint=(0.88, None), height=dp(250), auto_dismiss=True,
                     background="", background_color=(0, 0, 0, 0), overlay_color=(0, 0, 0, 0.55))
    card = Card(tone="surface", radius=26, pad=22, spacing=10, shadow=False, auto=False)
    card.size_hint = (1, 1)
    card.add_widget(Bubble("alert" if danger else "info", "soft", "red" if danger else "accent", 46))
    card.add_widget(Text(title, 19, bold=True))
    card.add_widget(Text(body, 13, "muted"))
    card.add_widget(Widget())
    row = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
    row.add_widget(PillButton("Cancel", view.dismiss, "soft", 50, size=14))

    def go():
        view.dismiss()
        on_ok()

    row.add_widget(PillButton(ok_text, go, "red" if danger else "primary", 50, size=14))
    card.add_widget(row)
    view.add_widget(card)
    view.open()
    return view


# --------------------------------------------------------------------------
# small extras
# --------------------------------------------------------------------------
class Chip(Label):
    """Small rounded tag, hugs its text."""

    def __init__(self, text, bg="soft", fg="accent", size=12, **kw):
        kw.setdefault("size_hint", (None, None))
        super().__init__(text=text, bold=True, font_size=sp(size), color=C(fg), **kw)
        with self.canvas.before:
            Color(*C(bg))
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(16)])
        self.bind(texture_size=self._fit, pos=self._upd, size=self._upd)
        self._fit()

    def _fit(self, *_):
        self.size = (self.texture_size[0] + dp(26), dp(32))

    def _upd(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        self._bg.radius = [self.height / 2.0]


class Progress(Widget):
    value = NumericProperty(0)

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(6))
        super().__init__(**kw)
        self.bind(pos=self._draw, size=self._draw, value=self._draw)

    def go(self, v, duration=0.25):
        Animation.cancel_all(self, "value")
        Animation(value=max(0.0, min(1.0, v)), duration=duration).start(self)

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*C("soft"))
            RoundedRectangle(pos=self.pos, size=self.size, radius=[self.height / 2.0])
            if self.value > 0.001:
                Color(1, 1, 1, 1)
                RoundedRectangle(pos=self.pos, size=(max(self.height, self.width * self.value), self.height),
                                 radius=[self.height / 2.0], texture=gradient_texture(C("accent2"), C("accent_dark")))


class Divider(Widget):
    def __init__(self, indent=0, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(1))
        super().__init__(**kw)
        self._indent = dp(indent)
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*C("line"))
            Line(points=[self.x + self._indent, self.y + self.height / 2.0, self.x + self.width, self.y + self.height / 2.0], width=dp(1))
