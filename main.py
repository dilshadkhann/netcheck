import os
import threading
from datetime import datetime

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import ScreenManager, SlideTransition
from kivy.utils import platform

from app import database
from app.services import diagnostics, insights
from app.themes import palette
from app.ui import widgets
from app.ui.screens import SettingsScreen, SpeedScreen, UsageScreen

APP_VERSION = "2.2.1"
TABS = [("Speed", "speed"), ("Usage", "chart"), ("Settings", "settings")]


def android_insets():
    """(top_px, bottom_px) of system bars that our window is drawn *behind*.

    Android 15 (target API 35) forces edge-to-edge, so the status bar and the
    gesture bar can overlap the app. We only pad when the window really covers
    the whole screen; on any failure we pad nothing (safe fallback).
    """
    if platform != "android":
        return 0, 0
    try:
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        res = activity.getResources()

        def dim(name):
            i = res.getIdentifier(name, "dimen", "android")
            return res.getDimensionPixelSize(i) if i > 0 else 0

        DisplayMetrics = autoclass("android.util.DisplayMetrics")
        metrics = DisplayMetrics()
        activity.getWindowManager().getDefaultDisplay().getRealMetrics(metrics)
        if Window.height >= metrics.heightPixels - 2:      # window covers the full screen
            return dim("status_bar_height"), dim("navigation_bar_height")
    except Exception as exc:                                  # pragma: no cover
        Logger.warning("NetCheck: inset detection failed: %s", exc)
    return 0, 0


class NetCheckApp(App):
    version = APP_VERSION

    # ------------------------------------------------------------------ build
    def build(self):
        self.title = "NetCheck"
        database.configure(os.path.join(self.user_data_dir, "netproof.db"))
        self.theme_mode = database.get_setting("theme", "light")
        self.interval = int(database.get_setting("interval", "300"))
        self.auto_enabled = database.get_setting("auto", "0") == "1"
        self.busy = False
        self.automatic_run = False
        self.error = None
        self._auto_event = None
        self._hist = None
        self.insets = (0, 0)
        self.status_text, self.status_color = "Ready to test", "accent"
        self.state = {"down": None, "up": None, "ping": None, "jitter": None, "when": "",
                      "series": {"down": [], "up": [], "ping": [], "jitter": []}}
        self.root_layout = FloatLayout()
        self.build_ui("Speed")
        Window.bind(on_keyboard=self._on_key, on_resize=lambda *_: Clock.schedule_once(self._apply_insets, 0.2))
        Clock.schedule_once(self._apply_insets, 0.6)
        self._schedule_auto()
        return self.root_layout

    def build_ui(self, current="Speed"):
        colors = palette(self.theme_mode)
        widgets.set_theme(colors, self.theme_mode)
        Window.clearcolor = colors["bg"]
        self.root_layout.clear_widgets()
        self.shell = BoxLayout(orientation="vertical", size_hint=(1, 1))
        self.sm = ScreenManager(transition=SlideTransition(duration=0.18))
        self.speed = SpeedScreen(self)
        self.usage = UsageScreen(self)
        self.settings = SettingsScreen(self)
        for s in (self.speed, self.usage, self.settings):
            self.sm.add_widget(s)
        self.sm.current = current
        self.nav = widgets.NavBar(TABS, self.navigate)
        self.nav.set_current(current, animate=False)
        self.shell.add_widget(self.sm)
        self.shell.add_widget(self.nav)
        self.root_layout.add_widget(self.shell)
        self.reload_state()
        self._apply_insets()

    def _apply_insets(self, *_):
        top, bottom = android_insets()
        self.insets = (top, bottom)
        self.shell.padding = [0, top, 0, 0]
        self.nav.set_bottom_inset(bottom)

    # ------------------------------------------------------------- navigation
    def navigate(self, name):
        if name == self.sm.current:
            return
        order = [t[0] for t in TABS]
        self.sm.transition.direction = "left" if order.index(name) > order.index(self.sm.current) else "right"
        self.sm.current = name
        self.nav.set_current(name)

    def _on_key(self, window, key, *args):
        if key == 27 and self.sm.current != "Speed":     # Android back / Esc
            self.navigate("Speed")
            return True
        return False

    def toast(self, message):
        t = widgets.Toast(message)
        t.center_x = self.root_layout.center_x
        t.y = dp(110) + self.insets[1]
        t.opacity = 0
        self.root_layout.add_widget(t)
        anim = Animation(opacity=1, duration=0.15) + Animation(opacity=1, duration=1.8) + Animation(opacity=0, duration=0.25)
        anim.bind(on_complete=lambda *_: self.root_layout.remove_widget(t))
        anim.start(t)

    # ------------------------------------------------------------------- data
    def parsed_history(self):
        if self._hist is None:
            self._hist = insights.parse_rows(database.history(500))
        return self._hist

    def reload_state(self):
        self._hist = None
        items = self.parsed_history()
        s = self.state
        for key in ("down", "up", "ping", "jitter"):
            s[key] = insights.latest(items, key)
            s["series"][key] = insights.series(items, key, 12)
        last = next((x for x in items if x["kind"] == "Speed test" and x["ok"]), None)
        s["when"] = insights.ago(last["dt"]) if last else ""
        self._set_status()
        self.speed.update()
        self.usage.refresh()

    def _set_status(self):
        if self.busy:
            self.status_text, self.status_color = ("Checking connection…" if self.automatic_run else "Testing…"), "accent"
        elif self.error:
            self.status_text, self.status_color = "Last test failed", "red"
        elif self.state["when"]:
            ping = self.state.get("ping")
            self.status_text = "Online" + (" · %.0f ms" % ping if ping is not None else "")
            self.status_color = "green"
        else:
            self.status_text, self.status_color = "Ready to test", "accent"

    # ----------------------------------------------------------------- testing
    def _ui(self, fn):
        Clock.schedule_once(lambda dt: fn(), 0)

    def _run(self, kind, work, automatic=False):
        if self.busy:
            return
        self.busy, self.automatic_run, self.error = True, automatic, None
        self._set_status()
        self.speed.update()
        if not automatic:
            self.speed.gauge.set_value(0, True, 0.3)
            self.speed.readout.text = "0"
            self.speed.live("Starting…", 0.02)

        def worker():
            try:
                result = work()
                database.save_result(kind, True, result.get("value"), result.get("details", "Success"))
                self._ui(lambda: self._finish(result, None))
            except Exception as exc:
                msg = str(exc) or exc.__class__.__name__
                database.save_result(kind, False, None, msg)
                self._ui(lambda: self._finish(None, msg))

        threading.Thread(target=worker, daemon=True).start()

    def _finish(self, result, error):
        self.busy = False
        was_auto = self.automatic_run
        self.automatic_run = False
        self.error = error
        self.reload_state()
        if error:
            self.toast("Test failed · " + error[:48])
        elif not was_auto:
            self.toast("Test complete")

    def start_speed_test(self):
        def work():
            def p_ping(i, n):
                self._ui(lambda: self.speed.live("Measuring latency…", 0.02 + 0.13 * i / n))

            q = diagnostics.connectivity(progress=p_ping)

            def p_down(mbps, frac):
                self._ui(lambda: self.speed.live("Testing download…", 0.15 + 0.6 * frac, mbps))

            self._ui(lambda: self.speed.live("Testing download…", 0.15, 0))
            down, db = diagnostics.download_test(progress=p_down)
            self._ui(lambda: self.speed.live("Testing upload…", 0.78, down))
            up, ub = diagnostics.upload_test()
            return {
                "value": down, "download": down, "upload": up,
                "latency": q["latency"], "jitter": q["jitter"], "loss": q["loss"],
                "details": f'Download {down:.2f} Mbps ({db/1e6:.1f} MB) · Upload {up:.2f} Mbps ({ub/1e6:.1f} MB) · '
                           f'Ping {q["latency"]:.1f} ms · Jitter {q["jitter"]:.1f} ms · HTTP probe loss {q["loss"]:.0f}%',
            }

        self._run("Speed test", work)

    def _auto_check(self, dt):
        if self.busy:
            return

        def work():
            r = diagnostics.connectivity()
            r["value"] = r["latency"]
            r["details"] = (f"Latency {r['latency']:.1f} ms · Jitter {r['jitter']:.1f} ms · "
                            f"HTTP probe loss {r['loss']:.0f}%")
            return r

        self._run("Connectivity", work, automatic=True)

    # --------------------------------------------------------------- settings
    def set_theme_mode(self, mode):
        if mode not in ("light", "dark") or mode == self.theme_mode:
            return

        previous_mode = self.theme_mode
        current_screen = self.sm.current

        try:
            database.set_setting("theme", mode)
            self.theme_mode = mode
            # Rebuild only after the toggle's own animation has completed.
            Clock.schedule_once(
                lambda dt: self._safe_rebuild_ui(current_screen, previous_mode),
                0.30
            )
        except Exception:
            self.theme_mode = previous_mode
            Logger.exception("NetCheck: could not change theme")
            try:
                database.set_setting("theme", previous_mode)
            except Exception:
                Logger.exception("NetCheck: could not restore theme setting")

    def _safe_rebuild_ui(self, current_screen, previous_mode):
        try:
            self.build_ui(current_screen)
        except Exception:
            Logger.exception("NetCheck: theme UI rebuild failed")
            self.theme_mode = previous_mode
            try:
                database.set_setting("theme", previous_mode)
                self.build_ui(current_screen)
            except Exception:
                Logger.exception("NetCheck: previous theme UI restore failed")

    def set_auto(self, enabled):
        previous = self.auto_enabled
        enabled = bool(enabled)

        if enabled == previous:
            return

        try:
            database.set_setting("auto", "1" if enabled else "0")
            self.auto_enabled = enabled
            self._schedule_auto()
        except Exception:
            Logger.exception("NetCheck: automatic-check setting failed")
            self.auto_enabled = previous
            try:
                database.set_setting("auto", "1" if previous else "0")
                self._schedule_auto()
            except Exception:
                Logger.exception("NetCheck: automatic-check rollback failed")

    def set_interval(self, seconds):
        previous = self.interval
        try:
            self.interval = int(seconds)
            if self.interval <= 0:
                raise ValueError("Interval must be positive")
            database.set_setting("interval", self.interval)
            self._schedule_auto()
        except Exception:
            Logger.exception("NetCheck: interval update failed")
            self.interval = previous
            try:
                database.set_setting("interval", previous)
                self._schedule_auto()
            except Exception:
                Logger.exception("NetCheck: interval rollback failed")

    def _schedule_auto(self):
        if self._auto_event is not None:
            self._auto_event.cancel()
            self._auto_event = None

        if self.auto_enabled:
            self._auto_event = Clock.schedule_interval(
                self._auto_check, max(1, self.interval)
            )

    def ask_clear_history(self):
        widgets.confirm_dialog("Clear all test history?",
                               "This permanently removes every saved result. Your preferences are kept.",
                               "Clear history", self._clear_history, danger=True)

    def _clear_history(self):
        database.clear_history()
        self.reload_state()
        self.toast("History cleared")

    # -------------------------------------------------------------- lifecycle
    def on_pause(self):
        return True

    def on_resume(self):
        Clock.schedule_once(self._apply_insets, 0.3)

    def on_stop(self):
        if self._auto_event:
            self._auto_event.cancel()


if __name__ == "__main__":
    NetCheckApp().run()
