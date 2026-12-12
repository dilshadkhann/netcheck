"""The three NetCheck screens. Each is built once and refreshed in place."""
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from app.services import insights
from app.ui.charts import AreaChart, Gauge, Sparkline
from app.ui.widgets import (
    C, Bubble, Card, Chip, Divider, Dot, Header, PillButton, Progress, Segmented, Text, Toggle, spacer,
)

PERIODS = ["Today", "Week", "Month", "All"]
INTERVALS = [(30, "30 s"), (60, "1 min"), (300, "5 min"), (900, "15 min")]
H_PAD = 20


def hexcol(name):
    r, g, b, _ = C(name)
    return "%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def page(header):
    """Screen skeleton: fixed header + scrolling content. Returns (root, content)."""
    root = BoxLayout(orientation="vertical")
    root.add_widget(header)
    sv = ScrollView(do_scroll_x=False, bar_width=0, scroll_type=["content"], effect_cls="ScrollEffect")
    content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(16),
                        padding=[dp(H_PAD), dp(6), dp(H_PAD), dp(18)])
    content.bind(minimum_height=content.setter("height"))
    sv.add_widget(content)
    root.add_widget(sv)
    return root, content, sv


def title_row(text, caption=None):
    box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
    box.bind(minimum_height=box.setter("height"))
    box.add_widget(Text(text, 22, bold=True))
    if caption:
        box.add_widget(Text(caption, 12, "muted"))
    return box


# ==========================================================================
# SPEED
# ==========================================================================
class Tile(Card):
    def __init__(self, title, icon, unit, color, hero=False):
        super().__init__(gradient=("accent2", "accent_dark") if hero else None, radius=22, pad=14, spacing=6,
                         auto=False, height=dp(144))
        self.unit, self.hero = unit, hero
        fg = "on_accent" if hero else "text"
        sub = (1, 1, 1, 0.85) if hero else "muted"
        top = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(8))
        top.add_widget(Bubble(icon, (1, 1, 1, 0.22) if hero else "soft", "on_accent" if hero else color, 30))
        top.add_widget(Text(title, 13, sub))
        self.add_widget(top)
        self.value = Text("—", 21, fg, bold=True)
        self.add_widget(self.value)
        self.spark = Sparkline((1, 1, 1, 1) if hero else color, fill_alpha=0.28 if hero else 0.18, height=dp(40))
        self.add_widget(self.spark)
        self._fg = fg
        self._sub = sub

    def set(self, num, series=None):
        if num is None:
            self.value.text = "—"
        else:
            unit_col = "ffffffd0" if self.hero else hexcol("muted")
            self.value.text = "%s [size=%dsp][color=%s]%s[/color][/size]" % (num, 12, unit_col, self.unit)
        self.spark.set_values(series or [])


class SpeedScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="Speed", **kw)
        self.app = app
        self.header = Header("Speed Test", "Ready to test",
                             left=("chart", lambda: app.navigate("Usage")),
                             right=("settings", lambda: app.navigate("Settings")))
        root, c, self.scroll = page(self.header)

        self.gauge = Gauge()
        c.add_widget(self.gauge)

        # live read-out under the dial
        self.readout = Text("0", 44, bold=True, halign="center")
        self.phase = Text("Tap start to measure your connection", 13, "muted", halign="center")
        c.add_widget(self.readout)
        c.add_widget(self.phase)
        self.progress = Progress()
        self.progress.opacity = 0
        c.add_widget(self.progress)
        self.button = PillButton("Start speed test", lambda: app.start_speed_test(), "primary", 58, icon="speed", size=16)
        c.add_widget(self.button)

        row1 = BoxLayout(size_hint_y=None, height=dp(144), spacing=dp(12))
        row2 = BoxLayout(size_hint_y=None, height=dp(144), spacing=dp(12))
        self.t_down = Tile("Download", "download", "Mbps", "accent", hero=True)
        self.t_up = Tile("Upload", "upload", "Mbps", "violet")
        self.t_ping = Tile("Ping", "ping", "ms", "teal")
        self.t_jit = Tile("Jitter", "jitter", "ms", "amber")
        row1.add_widget(self.t_down)
        row1.add_widget(self.t_up)
        row2.add_widget(self.t_ping)
        row2.add_widget(self.t_jit)
        c.add_widget(row1)
        c.add_widget(row2)

        c.add_widget(title_row("Connection quality", "Quick estimates from your latest test"))
        self.quality = Card(pad=[16, 8, 16, 8], spacing=0)
        c.add_widget(self.quality)
        c.add_widget(Text("A full speed test uses about 6 MB of data. Results are stored only on this device.", 11, "muted"))
        self.add_widget(root)
        self.update()

    # -- state -> widgets -------------------------------------------------
    def update(self):
        a = self.app
        s = a.state
        self.header.set_subtitle(a.status_text, a.status_color)
        busy = a.busy and not a.automatic_run
        self.button.disabled = busy
        self.button.text = "Testing…" if busy else "Start speed test"
        self.progress.opacity = 1 if busy else 0
        if not busy:
            self.phase.text = ("Last result · " + s["when"]) if s.get("when") else "Tap start to measure your connection"
            self.phase.color = C("muted")
        d = s.get("down")
        if not busy:
            self.gauge.set_value(d or 0, animate=True, duration=0.7)
            self.readout.text = ("%.2f [size=18sp][color=%s]Mbps[/color][/size]" % (d, hexcol("muted"))) if d is not None else "—"
        series = s["series"]
        self.t_down.set("%.2f" % d if d is not None else None, series["down"])
        self.t_up.set("%.2f" % s["up"] if s.get("up") is not None else None, series["up"])
        self.t_ping.set("%.1f" % s["ping"] if s.get("ping") is not None else None, series["ping"])
        self.t_jit.set("%.1f" % s["jitter"] if s.get("jitter") is not None else None, series["jitter"])
        self._quality()

    def live(self, phase, frac, mbps=None):
        self.phase.text = phase
        self.phase.color = C("accent")
        self.progress.go(frac)
        if mbps is not None:
            self.gauge.set_value(mbps, True, 0.2)
            self.readout.text = "%.2f [size=18sp][color=%s]Mbps[/color][/size]" % (mbps, hexcol("muted"))

    def _quality(self):
        s = self.app.state
        self.quality.clear_widgets()
        v = insights.verdicts(s.get("down"), s.get("up"), s.get("ping"), s.get("jitter"))
        if not v:
            self.quality.add_widget(Text("Run a speed test to see how your connection handles calls, streaming and gaming.",
                                         13, "muted"))
            self.quality.padding = [dp(16), dp(14), dp(16), dp(14)]
            return
        self.quality.padding = [dp(16), dp(8), dp(16), dp(8)]
        colors = {"Good": "green", "Fair": "amber", "Poor": "red"}
        for i, (label, icon, rating) in enumerate(v):
            row = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(12))
            row.add_widget(Bubble(icon, "soft", colors[rating], 38, square=True))
            name = AnchorLayout(anchor_x="left", anchor_y="center")
            name.add_widget(Text(label, 15, bold=True))
            row.add_widget(name)
            holder = AnchorLayout(anchor_x="right", anchor_y="center", size_hint_x=None, width=dp(78))
            col = C(colors[rating])
            holder.add_widget(Chip(rating, (col[0], col[1], col[2], 0.16), colors[rating], 12))
            row.add_widget(holder)
            self.quality.add_widget(row)
            if i < len(v) - 1:
                self.quality.add_widget(Divider(indent=50))


# ==========================================================================
# USAGE
# ==========================================================================
class HistoryCard(Card):
    def __init__(self, x, hero=False):
        super().__init__(gradient=("accent2", "accent_dark") if hero else None, radius=22, pad=16, spacing=12)
        fg = "on_accent" if hero else "text"
        sub = (1, 1, 1, 0.8) if hero else "muted"
        ok = x["ok"]
        is_speed = x["kind"] == "Speed test"
        top = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(12))
        icon = ("speed" if is_speed else "wifi") if ok else "alert"
        bg = (1, 1, 1, 0.22) if hero else "soft"
        ic = "on_accent" if hero else ("accent" if ok else "red")
        top.add_widget(Bubble(icon, bg, ic, 44))
        mid = BoxLayout(orientation="vertical", spacing=dp(1))
        mid.add_widget(Widget())
        mid.add_widget(Text(x["kind"], 16, fg, bold=True))
        stamp = x["dt"].strftime("%d %b · %I:%M %p") if x["dt"] else str(x["at"])
        mid.add_widget(Text(stamp, 12, sub))
        mid.add_widget(Widget())
        top.add_widget(mid)
        if ok:
            if is_speed and x["down"] is not None:
                big = "%.1f [size=12sp]Mbps[/size]" % x["down"]
            elif x["ping"] is not None:
                big = "%.0f [size=12sp]ms[/size]" % x["ping"]
            else:
                big = ""
            top.add_widget(Text(big, 17, fg, bold=True, halign="right", size_hint_x=None, width=dp(104)))
        self.add_widget(top)

        stats = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        stats.add_widget(self._stat("Status", "Success" if ok else "Failed", fg, sub, dot=("green" if not hero else "on_accent") if ok else "red"))
        stats.add_widget(self._stat("Ping", "%.0f ms" % x["ping"] if x["ping"] is not None else "—", fg, sub))
        mb = x["down_mb"] + x["up_mb"]
        stats.add_widget(self._stat("Data", insights.fmt_mb(mb) if mb else "—", fg, sub))
        self.add_widget(stats)
        if not ok and x["details"]:
            self.add_widget(Text(x["details"][:110], 11, sub))

    @staticmethod
    def _stat(label, value, fg, sub, dot=None):
        col = BoxLayout(orientation="vertical", spacing=dp(2))
        col.add_widget(Text(label, 11, sub))
        if dot:
            r = BoxLayout(size_hint_y=None, height=dp(20), spacing=dp(6))
            d = AnchorLayout(size_hint_x=None, width=dp(8))
            d.add_widget(Dot(dot, 8))
            r.add_widget(d)
            r.add_widget(Text(value, 14, fg, bold=True))
            col.add_widget(r)
        else:
            col.add_widget(Text(value, 14, fg, bold=True))
        return col


class UsageScreen(Screen):
    PAGE = 12

    def __init__(self, app, **kw):
        super().__init__(name="Usage", **kw)
        self.app = app
        self.period = "All"
        self.shown = self.PAGE
        header = Header("Data Usage", "Your test history", left=("back", lambda: app.navigate("Speed")),
                        right=("repeat", self.refresh))
        root, c, self.scroll = page(header)

        # headline numbers (sit directly on the background, like the design)
        top = BoxLayout(size_hint_y=None, height=dp(66))
        left = BoxLayout(orientation="vertical", spacing=dp(2))
        left.add_widget(Text("Recorded test data", 13, "muted"))
        self.total = Text("0 MB", 32, bold=True)
        left.add_widget(self.total)
        top.add_widget(left)
        self.count_holder = AnchorLayout(anchor_x="right", anchor_y="top", size_hint_x=None, width=dp(110))
        top.add_widget(self.count_holder)
        c.add_widget(top)

        stats = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(8))
        self.s_down, self.s_up, self.s_rate = Text("—", 22, bold=True), Text("—", 22, bold=True), Text("—", 22, bold=True)
        for label, w in (("Download", self.s_down), ("Upload", self.s_up), ("Success", self.s_rate)):
            col = BoxLayout(orientation="vertical", spacing=dp(2))
            col.add_widget(Text(label, 13, "muted"))
            col.add_widget(w)
            stats.add_widget(col)
        c.add_widget(stats)

        self.seg = Segmented(PERIODS, index=PERIODS.index(self.period), on_change=self._period)
        c.add_widget(self.seg)

        c.add_widget(title_row("Analysis", "Download speed per speed test"))
        self.chart_card = Card(pad=[12, 12, 12, 8], auto=False, height=dp(246))
        self.chart = AreaChart("Mbps")
        self.chart.size_hint_y = 1
        self.chart_card.add_widget(self.chart)
        c.add_widget(self.chart_card)

        self.hist_title = title_row("History")
        c.add_widget(self.hist_title)
        self.list = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12))
        self.list.bind(minimum_height=self.list.setter("height"))
        c.add_widget(self.list)
        self.more_holder = BoxLayout(orientation="vertical", size_hint_y=None, spacing=0)
        self.more_holder.bind(minimum_height=self.more_holder.setter("height"))
        c.add_widget(self.more_holder)
        self.add_widget(root)

    def _period(self, i, name):
        self.period = name
        self.shown = self.PAGE
        self.refresh()
        self.scroll.scroll_y = 1

    def refresh(self, *_):
        items = insights.in_period(self.app.parsed_history(), self.period)
        t = insights.totals(items)
        self.total.text = insights.fmt_mb(t["down_mb"] + t["up_mb"])
        self.s_down.text = insights.fmt_mb(t["down_mb"])
        self.s_up.text = insights.fmt_mb(t["up_mb"])
        self.s_rate.text = "%.0f%%" % t["rate"] if t["rate"] is not None else "—"
        self.count_holder.clear_widgets()
        self.count_holder.add_widget(Chip("%d test%s" % (t["count"], "" if t["count"] == 1 else "s"), "soft", "accent", 13))

        speed = [x for x in items if x["kind"] == "Speed test" and x["ok"] and x["down"] is not None]
        speed = list(reversed(speed))[-24:]
        fmt = "%I:%M %p" if self.period == "Today" else "%d %b"
        self.chart.set_data([x["down"] for x in speed], [x["dt"].strftime(fmt) if x["dt"] else "" for x in speed])

        self._history(items)

    def _history(self, items):
        self.list.clear_widgets()
        self.more_holder.clear_widgets()
        if not items:
            card = Card(pad=20, spacing=10)
            card.add_widget(Bubble("clock", "soft", "accent", 46))
            card.add_widget(Text("Nothing here yet", 17, bold=True))
            card.add_widget(Text("Run a speed test and it will show up in this period.", 13, "muted"))
            self.list.add_widget(card)
            return
        for i, x in enumerate(items[:self.shown]):
            self.list.add_widget(HistoryCard(x, hero=(i == 0)))
        if len(items) > self.shown:
            left = len(items) - self.shown
            self.more_holder.add_widget(spacer(4))
            self.more_holder.add_widget(PillButton("Show more (%d)" % left, self._more, "soft", 48, size=14))

    def _more(self):
        self.shown += self.PAGE
        self.refresh()


# ==========================================================================
# SETTINGS
# ==========================================================================
class Row(ButtonBehavior, BoxLayout):
    def __init__(self, icon, title, subtitle=None, right=None, tint="accent", on_tap=None, title_color="text"):
        super().__init__(orientation="horizontal", size_hint_y=None, spacing=dp(14), padding=[0, dp(10)])
        self.bind(minimum_height=self.setter("height"))
        self.add_widget(Bubble(icon, "soft", tint, 40, square=True))
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        col.bind(minimum_height=col.setter("height"))
        col.add_widget(Text(title, 15, title_color, bold=True))
        if subtitle:
            col.add_widget(Text(subtitle, 12, "muted"))
        holder = AnchorLayout(anchor_y="center")
        holder.add_widget(col)
        self.add_widget(holder)
        if right is not None:
            h = AnchorLayout(size_hint_x=None, width=right.width + dp(2), anchor_x="right", anchor_y="center")
            h.add_widget(right)
            self.add_widget(h)
        if on_tap:
            self.bind(on_release=lambda *_: on_tap())


class SettingsScreen(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="Settings", **kw)
        self.app = app
        header = Header("Settings", "Make NetCheck yours", left=("back", lambda: app.navigate("Speed")))
        root, c, self.scroll = page(header)

        # identity card
        hero = Card(gradient=("accent2", "accent_dark"), radius=24, pad=18, spacing=4)
        top = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(14))
        top.add_widget(Bubble("speed", (1, 1, 1, 0.22), "on_accent", 54))
        col = BoxLayout(orientation="vertical", spacing=dp(1))
        col.add_widget(Widget())
        col.add_widget(Text("NetCheck", 20, "on_accent", bold=True))
        col.add_widget(Text("Version %s · DKonio" % app.version, 12, (1, 1, 1, 0.85)))
        col.add_widget(Widget())
        top.add_widget(col)
        hero.add_widget(top)
        hero.add_widget(spacer(2))
        hero.add_widget(Text("Network diagnostics, speed and connection insights.", 13, (1, 1, 1, 0.9)))
        c.add_widget(hero)

        # appearance
        c.add_widget(title_row("Appearance"))
        g = Card(pad=[16, 4, 16, 4], spacing=0)
        self.dark = Toggle(app.theme_mode == "dark", lambda v: app.set_theme_mode("dark" if v else "light"))
        g.add_widget(Row("contrast", "Dark mode", "Easier on the eyes at night", self.dark, "violet"))
        c.add_widget(g)

        # automation
        c.add_widget(title_row("Automation"))
        g = Card(pad=[16, 4, 16, 12], spacing=0)
        self.auto = Toggle(app.auto_enabled, app.set_auto)
        g.add_widget(Row("repeat", "Automatic checks", "Runs only while NetCheck is open", self.auto, "teal"))
        g.add_widget(Divider(indent=54))
        g.add_widget(spacer(10))
        g.add_widget(Text("Check every", 13, "muted"))
        g.add_widget(spacer(6))
        idx = [v for v, _ in INTERVALS].index(app.interval) if app.interval in [v for v, _ in INTERVALS] else 2
        self.interval = Segmented([n for _, n in INTERVALS], idx, lambda i, n: app.set_interval(INTERVALS[i][0]), height=44)
        g.add_widget(self.interval)
        c.add_widget(g)

        # privacy + data
        c.add_widget(title_row("Privacy & data"))
        g = Card(pad=[16, 4, 16, 4], spacing=0)
        g.add_widget(Row("shield", "Stays on your device",
                         "History and preferences are stored locally. Speed tests contact Cloudflare and use mobile data.",
                         None, "green"))
        g.add_widget(Divider(indent=54))
        g.add_widget(Row("trash", "Clear test history", "Removes saved results. Preferences are kept.", None, "red",
                         on_tap=app.ask_clear_history, title_color="red"))
        c.add_widget(g)
        c.add_widget(Text("NetCheck %s" % app.version, 11, "muted", halign="center"))
        self.add_widget(root)
