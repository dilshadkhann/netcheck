"""Gauge, sparkline and area chart widgets."""
import math

from kivy.animation import Animation
from kivy.graphics import Color, Ellipse, Line, Mesh, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import ListProperty, NumericProperty
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from app.ui.widgets import C, Text, arc_pts, fade_texture, lerp, mid, smooth

SCALE = [0, 5, 10, 25, 50, 100, 250, 500, 1000]


def value_to_frac(v):
    """Piece-wise scale so that everyday speeds (5-100 Mbps) use most of the dial."""
    v = max(0.0, float(v or 0))
    last = len(SCALE) - 1
    for i in range(last):
        a, b = SCALE[i], SCALE[i + 1]
        if v <= b:
            return (i + (v - a) / float(b - a)) / last
    return 1.0


def fmt_axis(v):
    if v >= 100 or abs(v - round(v)) < 0.05:
        return "%d" % round(v)
    return "%.1f" % v


# --------------------------------------------------------------------------
class Gauge(Widget):
    frac = NumericProperty(0)

    def __init__(self, **kw):
        kw.setdefault("size_hint_y", None)
        super().__init__(**kw)
        self._labels = []
        for v in SCALE:
            lab = Label(text=str(v), font_size=sp(11), color=C("muted"), size_hint=(None, None), size=(dp(40), dp(18)))
            self._labels.append(lab)
            self.add_widget(lab)
        self.bind(width=self._fit_h)
        self.bind(pos=self._draw, size=self._draw, frac=self._draw)
        self._fit_h()

    def _fit_h(self, *_):
        self.height = self.width * 0.70 + dp(34)

    def _geo(self):
        R = self.width * 0.40
        return self.x + self.width / 2.0, self.y + self.height - dp(18) - R, R

    def set_value(self, mbps, animate=True, duration=0.35):
        target = value_to_frac(mbps)
        Animation.cancel_all(self, "frac")
        if animate:
            Animation(frac=target, duration=duration, t="out_quad").start(self)
        else:
            self.frac = target

    def _draw(self, *_):
        if self.width < 10:
            return
        self.canvas.before.clear()
        cx, cy, R = self._geo()
        stroke = max(dp(12), R * 0.085)
        f = max(0.0, min(1.0, self.frac))
        a_start = 225.0
        with self.canvas.before:
            # track
            Color(*C("soft"))
            Line(points=arc_pts(cx, cy, R, a_start, a_start - 270, 70), width=stroke, cap="round", joint="round")
            # gradient progress (round caps overlap, so the seams are invisible)
            n = max(1, int(30 * f))
            span = max(f, 0.004)
            c0, c1 = C("accent_dark"), C("accent2")
            for i in range(n):
                f0, f1 = span * i / n, span * (i + 1) / n
                Color(*lerp(c0, c1, min(1.0, (f0 + f1) / 2.0 * 1.5)))
                Line(points=arc_pts(cx, cy, R, a_start - 270 * f0, a_start - 270 * f1, 4), width=stroke, cap="round")
            # inner ring
            Color(*C("soft"))
            Line(points=arc_pts(cx, cy, R * 0.46, 0, 360, 56), width=dp(5))
            Color(*C("accent", 0.35))
            Line(points=arc_pts(cx, cy, R * 0.46 - dp(5), 0, 360, 56), width=dp(1))
            # needle
            ang = math.radians(a_start - 270 * f)
            tipx, tipy = cx + math.cos(ang) * R * 0.66, cy + math.sin(ang) * R * 0.66
            tailx, taily = cx - math.cos(ang) * R * 0.12, cy - math.sin(ang) * R * 0.12
            Color(*C("accent"))
            Line(points=[tailx, taily, tipx, tipy], width=dp(4.2), cap="round")
            # hub
            Color(*C("accent", 0.18))
            Ellipse(pos=(cx - dp(22), cy - dp(22)), size=(dp(44), dp(44)))
            Color(*C("accent"))
            Ellipse(pos=(cx - dp(14), cy - dp(14)), size=(dp(28), dp(28)))
            Color(1, 1, 1, 1)
            Ellipse(pos=(cx - dp(5), cy - dp(5)), size=(dp(10), dp(10)))
        # scale numbers
        rl = R - stroke / 2.0 - dp(15)
        last = len(SCALE) - 1
        for i, lab in enumerate(self._labels):
            a = math.radians(a_start - 270.0 * i / last)
            lab.center = (cx + math.cos(a) * rl, cy + math.sin(a) * rl)


# --------------------------------------------------------------------------
class Sparkline(Widget):
    def __init__(self, color="accent", fill_alpha=0.22, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(42))
        super().__init__(**kw)
        self._color = color
        self._fill = fill_alpha
        self.values = []
        self.bind(pos=self._draw, size=self._draw)

    def set_values(self, values):
        self.values = [float(v) for v in values][-14:]
        self._draw()

    def _col(self, a=1.0):
        c = C(self._color)
        return (c[0], c[1], c[2], a)

    def _draw(self, *_):
        self.canvas.clear()
        w, h = self.size
        if w < 4 or h < 4:
            return
        x0, y0 = self.pos
        pad = dp(3)
        vals = self.values
        with self.canvas:
            if len(vals) < 2:
                Color(*self._col(0.45))
                Line(points=[x0 + pad, y0 + h * 0.45, x0 + w - pad, y0 + h * 0.45], width=dp(1.2),
                     dash_length=dp(3), dash_offset=dp(3))
                return
            lo, hi = min(vals), max(vals)
            rng = hi - lo
            n = len(vals)
            pts = []
            for i, v in enumerate(vals):
                t = (v - lo) / rng if rng > 1e-9 else 0.5
                pts.append((x0 + pad + (w - 2 * pad) * i / (n - 1), y0 + h * 0.12 + h * 0.76 * t))
            flat = smooth(pts)
            verts = []
            for i in range(0, len(flat), 2):
                x, y = flat[i], flat[i + 1]
                verts += [x, y, 0, max(0.0, min(1.0, (y - y0) / h)), x, y0, 0, 0]
            Color(*self._col(self._fill))
            Mesh(vertices=verts, indices=list(range(len(verts) // 4)), mode="triangle_strip", texture=fade_texture())
            Color(*self._col(1))
            Line(points=flat, width=dp(1.7), cap="round", joint="round")
            lx, ly = flat[-2], flat[-1]
            Ellipse(pos=(lx - dp(3), ly - dp(3)), size=(dp(6), dp(6)))


# --------------------------------------------------------------------------
class AreaChart(Widget):
    """Smooth area chart with grid, axis labels and a tap-to-inspect bubble."""
    sel = NumericProperty(-1)

    def __init__(self, unit="Mbps", **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("height", dp(210))
        super().__init__(**kw)
        self.unit = unit
        self.values = []
        self.xlabels = []
        self._top = 1.0
        self._labs = []
        self._bub = Label(font_size=sp(12), bold=True, color=C("on_accent"), size_hint=(None, None))
        self._empty = Text("Run a speed test to see your trend", 13, "muted", halign="center")
        self.bind(pos=self._draw, size=self._draw, sel=self._draw)

    # --- data -----------------------------------------------------------
    def set_data(self, values, xlabels):
        self.values = [float(v) for v in values]
        self.xlabels = list(xlabels)
        hi = max(self.values) if self.values else 1.0
        raw = max(hi * 1.15, 1.0)
        p = 10 ** math.floor(math.log10(raw))
        self._top = next(m * p for m in (1, 2, 2.5, 3, 5, 10) if m * p >= raw)
        self.sel = len(self.values) - 1 if self.values else -1
        self._draw()

    def _plot(self):
        left, right, top, bottom = dp(38), dp(12), dp(30), dp(26)
        return self.x + left, self.y + bottom, self.width - left - right, self.height - top - bottom

    def _pt(self, i, px, py, pw, ph):
        n = len(self.values)
        x = px + (pw * i / (n - 1) if n > 1 else pw / 2.0)
        return x, py + ph * min(1.0, self.values[i] / self._top)

    # --- touch ------------------------------------------------------------
    def on_touch_down(self, touch):
        if self.values and self.collide_point(*touch.pos):
            px, py, pw, ph = self._plot()
            n = len(self.values)
            best = min(range(n), key=lambda i: abs(self._pt(i, px, py, pw, ph)[0] - touch.x))
            self.sel = best
        return super().on_touch_down(touch)

    # --- drawing ----------------------------------------------------------
    def _clear_labels(self):
        for lab in self._labs:
            self.remove_widget(lab)
        self._labs = []
        for w in (self._bub, self._empty):
            if w.parent is self:
                self.remove_widget(w)

    def _draw(self, *_):
        if self.width < 20:
            return
        # Everything we paint goes into canvas.before; child labels live in the
        # normal canvas and must never be wiped by a redraw.
        self.canvas.before.clear()
        self._clear_labels()
        px, py, pw, ph = self._plot()
        n = len(self.values)
        pts = [self._pt(i, px, py, pw, ph) for i in range(n)]
        flat = smooth(pts, 8) if n > 2 else [v for p in pts for v in p]
        sel_geom = None
        with self.canvas.before:
            for k in range(4):
                gy = py + ph * k / 3.0
                Color(*C("line"))
                Line(points=[px, gy, px + pw, gy], width=dp(1), dash_length=dp(3), dash_offset=dp(4))
            if n > 1:
                verts = []
                for i in range(0, len(flat), 2):
                    x, y = flat[i], flat[i + 1]
                    verts += [x, y, 0, max(0.0, min(1.0, (y - py) / ph)), x, py, 0, 0]
                Color(*C("accent", 0.30))
                Mesh(vertices=verts, indices=list(range(len(verts) // 4)), mode="triangle_strip", texture=fade_texture())
                Color(*C("accent"))
                Line(points=flat, width=dp(2.4), cap="round", joint="round")
            if 0 <= self.sel < n:
                sx, sy = pts[self.sel]
                Color(*C("accent", 0.45))
                Line(points=[sx, py, sx, sy], width=dp(1.2), dash_length=dp(3), dash_offset=dp(3))
                Color(*C("accent", 0.2))
                Ellipse(pos=(sx - dp(11), sy - dp(11)), size=(dp(22), dp(22)))
                Color(1, 1, 1, 1)
                Ellipse(pos=(sx - dp(7), sy - dp(7)), size=(dp(14), dp(14)))
                Color(*C("accent"))
                Ellipse(pos=(sx - dp(4.5), sy - dp(4.5)), size=(dp(9), dp(9)))
                self._bub.text = "%s %s" % (fmt_axis(self.values[self.sel]), self.unit)
                self._bub.texture_update()
                bw, bh = self._bub.texture_size[0] + dp(18), dp(24)
                bx = min(max(sx - bw / 2.0, self.x + dp(4)), self.x + self.width - bw - dp(4))
                by = min(sy + dp(14), self.y + self.height - bh - dp(2))
                Color(*C("accent"))
                RoundedRectangle(pos=(bx, by), size=(bw, bh), radius=[dp(12)])
                sel_geom = (bx, by, bw, bh)
        # labels (children) - created outside any canvas context
        for k in range(4):
            gy = py + ph * k / 3.0
            lab = Label(text=fmt_axis(self._top * k / 3.0), font_size=sp(10), color=C("muted"),
                        size_hint=(None, None), size=(dp(34), dp(14)), halign="right", valign="middle")
            lab.text_size = lab.size
            lab.pos = (self.x, gy - dp(7))
            self._labs.append(lab)
            self.add_widget(lab)
        if not self.values:
            self._empty.size = (self.width - dp(40), dp(24))
            self._empty.center = (self.x + self.width / 2.0, py + ph / 2.0)
            self.add_widget(self._empty)
            return
        if sel_geom:
            bx, by, bw, bh = sel_geom
            self._bub.size = (bw, bh)
            self._bub.pos = (bx, by)
            self.add_widget(self._bub)
        m = len(self.xlabels)
        if m:
            idx = sorted({int(round(i * (m - 1) / 4.0)) for i in range(5)}) if m > 5 else list(range(m))
            for i in idx:
                x, _ = self._pt(min(i, n - 1), px, py, pw, ph)
                lab = Label(text=self.xlabels[i], font_size=sp(10), color=C("muted"), size_hint=(None, None),
                            size=(dp(60), dp(14)))
                lab.center = (min(max(x, self.x + dp(30)), self.x + self.width - dp(30)), self.y + dp(11))
                self._labs.append(lab)
                self.add_widget(lab)
