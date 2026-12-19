"""
TextMood - Universal Human Sentiment & Emotion Intelligence Platform
Modern dark / light interface with rounded cards, pill buttons, animated bars,
a mood scale, and feature charts. Works fully offline.

Features:
1. Universal Mood & Emotion Analysis (Daily Thoughts, Work, Relationships, Reviews)
2. Persistent Saved Reports (Save analyses, track over time, revisit later)
3. Batch File Analytics (CSV / TXT upload with aggregate metrics & export)
4. Link to CSV (paste a page link, save its comments as a CSV file)
"""

import sys
import os
import io
import re
import csv
import queue
import threading
import importlib.util
import traceback
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from tkinter import font as tkfont


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller bundle."""
    base_dirs = []
    if hasattr(sys, '_MEIPASS'):
        base_dirs.append(sys._MEIPASS)
        base_dirs.append(os.path.join(sys._MEIPASS, "vaderSentiment"))

    script_dir = os.path.dirname(os.path.abspath(__file__))
    base_dirs.extend([
        script_dir,
        os.path.join(script_dir, "vaderSentiment"),
        os.getcwd(),
        os.path.join(os.getcwd(), "vaderSentiment")
    ])

    for base in base_dirs:
        cand = os.path.join(base, relative_path)
        if os.path.exists(cand):
            return cand
        cand_base = os.path.join(base, os.path.basename(relative_path))
        if os.path.exists(cand_base):
            return cand_base

    return relative_path


# --- Robust VADER Loader ---
def get_vader_class():
    try:
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
        return SentimentIntensityAnalyzer
    except (ImportError, ModuleNotFoundError):
        pass

    try:
        from vaderSentiment import SentimentIntensityAnalyzer
        return SentimentIntensityAnalyzer
    except (ImportError, ModuleNotFoundError):
        pass

    vader_file = resource_path("vaderSentiment.py")
    if os.path.exists(vader_file):
        spec = importlib.util.spec_from_file_location("vaderSentiment_local", vader_file)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.SentimentIntensityAnalyzer

    raise ImportError("Could not find vaderSentiment.py.")


BaseSentimentIntensityAnalyzer = get_vader_class()


class SafeSentimentAnalyzer(BaseSentimentIntensityAnalyzer):
    def __init__(self, lexicon_file="vader_lexicon.txt", emoji_lexicon="emoji_utf8_lexicon.txt"):
        lex_path = resource_path(lexicon_file)
        if not os.path.exists(lex_path):
            raise FileNotFoundError(f"Lexicon file not found: {lexicon_file}")

        with io.open(lex_path, encoding='utf-8') as f:
            self.lexicon_full_filepath = f.read()
        self.lexicon = self.make_lex_dict()

        emoji_path = resource_path(emoji_lexicon)
        if not os.path.exists(emoji_path):
            raise FileNotFoundError(f"Emoji lexicon file not found: {emoji_lexicon}")

        with io.open(emoji_path, encoding='utf-8') as f:
            self.emoji_full_filepath = f.read()
        self.emojis = self.make_emoji_dict()


# Import Universal Engine
try:
    from sentiment_engine import UniversalSentimentEngine
except (ImportError, ModuleNotFoundError):
    eng_file = resource_path("sentiment_engine.py")
    spec = importlib.util.spec_from_file_location("sentiment_engine", eng_file)
    eng_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(eng_mod)
    UniversalSentimentEngine = eng_mod.UniversalSentimentEngine

# Import Database Storage
try:
    from storage import TextMoodDatabase
except (ImportError, ModuleNotFoundError):
    db_file = resource_path("storage.py")
    spec = importlib.util.spec_from_file_location("storage", db_file)
    db_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db_mod)
    TextMoodDatabase = db_mod.TextMoodDatabase

# Import Batch Processor
try:
    from batch_processor import BatchReviewProcessor
except (ImportError, ModuleNotFoundError):
    batch_file = resource_path("batch_processor.py")
    spec = importlib.util.spec_from_file_location("batch_processor", batch_file)
    batch_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch_mod)
    BatchReviewProcessor = batch_mod.BatchReviewProcessor

# Import Feature (Aspect) Engine
try:
    from aspect_analyzer import ReviewDiagnosticsEngine
except (ImportError, ModuleNotFoundError):
    asp_file = resource_path("aspect_analyzer.py")
    spec = importlib.util.spec_from_file_location("aspect_analyzer", asp_file)
    asp_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(asp_mod)
    ReviewDiagnosticsEngine = asp_mod.ReviewDiagnosticsEngine

# Import Link to CSV helpers
try:
    from link_fetcher import detect_platform, fetch_comments, load_comments_file, LinkFetchError, PLATFORMS
except (ImportError, ModuleNotFoundError):
    lf_file = resource_path("link_fetcher.py")
    spec = importlib.util.spec_from_file_location("link_fetcher", lf_file)
    lf_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lf_mod)
    detect_platform = lf_mod.detect_platform
    fetch_comments = lf_mod.fetch_comments
    load_comments_file = lf_mod.load_comments_file
    LinkFetchError = lf_mod.LinkFetchError
    PLATFORMS = lf_mod.PLATFORMS

# Import small canvas charts
try:
    from mood_charts import PieChart, HBarChart, HistogramChart, DotPlot, FeatureDotChart
except (ImportError, ModuleNotFoundError):
    ch_file = resource_path("mood_charts.py")
    spec = importlib.util.spec_from_file_location("mood_charts", ch_file)
    ch_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ch_mod)
    PieChart = ch_mod.PieChart
    HBarChart = ch_mod.HBarChart
    HistogramChart = ch_mod.HistogramChart
    DotPlot = ch_mod.DotPlot
    FeatureDotChart = ch_mod.FeatureDotChart


# ==========================================================
# THEMES
# ==========================================================
DARK = {
    "name": "dark",
    "bg": "#0b1120",
    "sidebar": "#070c18",
    "side_hover": "#121c30",
    "card": "#121b2e",
    "card_border": "#22304d",
    "input": "#0a1222",
    "text": "#f1f5f9",
    "muted": "#8b9bb8",
    "accent": "#6366f1",
    "accent_hover": "#7c7ff5",
    "accent_soft": "#1c2544",
    "accent_fg": "#a5b4fc",
    "on_accent": "#ffffff",
    "pos": "#22c55e",
    "pos_hover": "#16a34a",
    "on_pos": "#ffffff",
    "neu": "#f59e0b",
    "neutral": "#38bdf8",
    "mixed": "#f59e0b",
    "neg": "#f43f5e",
    "neg_hover": "#e11d48",
    "chip": "#1a2640",
    "chip_border": "#2a3a5c",
    "track": "#1b2740",
    "hover": "#22314f",
    "knob": "#ffffff",
}

LIGHT = {
    "name": "light",
    "bg": "#f3f5fb",
    "sidebar": "#ffffff",
    "side_hover": "#f1f4fa",
    "card": "#ffffff",
    "card_border": "#e2e8f2",
    "input": "#f7f9fd",
    "text": "#0f172a",
    "muted": "#64748b",
    "accent": "#5b5cf0",
    "accent_hover": "#4a4bdb",
    "accent_soft": "#eef0ff",
    "accent_fg": "#4b4cd6",
    "on_accent": "#ffffff",
    "pos": "#16a34a",
    "pos_hover": "#15803d",
    "on_pos": "#ffffff",
    "neu": "#d97706",
    "neutral": "#0284c7",
    "mixed": "#d97706",
    "neg": "#e11d48",
    "neg_hover": "#be123c",
    "chip": "#eef2fb",
    "chip_border": "#dce3f0",
    "track": "#e6ebf5",
    "hover": "#dfe6f3",
    "knob": "#ffffff",
}

UI_FAMILY = "Segoe UI"


def _font(size=10, weight="normal"):
    return (UI_FAMILY, size) if weight == "normal" else (UI_FAMILY, size, weight)


def _round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """Draw a rounded rectangle on a canvas and return its item id."""
    r = max(0.0, min(r, abs(x2 - x1) / 2.0, abs(y2 - y1) / 2.0))
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, splinesteps=24, **kw)


def _short(text, n=16):
    text = str(text)
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def _wh(widget):
    """Width and height in pixels. Safe before the widget is on screen."""
    try:
        return int(float(widget.winfo_width())), int(float(widget.winfo_height()))
    except (tk.TclError, ValueError, TypeError):
        return 1, 1


# ==========================================================
# SMALL UI WIDGETS
# ==========================================================
class Card(tk.Canvas):
    """A rounded panel. Add your widgets to `card.body`."""

    def __init__(self, parent, t, radius=16, fill_key="card", border_key="card_border"):
        self._pb = parent.cget("bg")
        super().__init__(parent, bg=self._pb, highlightthickness=0, bd=0, width=1, height=1)
        self._fill = t[fill_key] if fill_key else t["card"]
        self._border = t[border_key] if border_key else self._fill
        self._radius = radius
        self._nat = (1, 1)
        self._last = None
        self.body = tk.Frame(self, bg=self._fill)
        self._win = self.create_window(0, 0, anchor="nw", window=self.body)
        self.body.bind("<Configure>", self._on_body)
        self.bind("<Configure>", self._on_canvas)
        # Content can change later (chips, labels, charts). Poll the wanted size.
        self.after(80, self._poll)

    def _on_body(self, _e=None):
        self._sync_nat()

    def _sync_nat(self):
        w = self.body.winfo_reqwidth()
        h = self.body.winfo_reqheight()
        if (w, h) != self._nat and w > 0 and h > 0:
            self._nat = (w, h)
            self.configure(width=w, height=h)
            self._redraw()

    def _poll(self):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        try:
            self._sync_nat()
            self.after(150, self._poll)
        except tk.TclError:
            return

    def _on_canvas(self, _e=None):
        self._redraw()

    def _redraw(self):
        w, h = _wh(self)
        if w < 8 or h < 8:
            return
        key = (w, h)
        if key == self._last:
            return
        self._last = key
        self.delete("bgshape")
        _round_rect(self, 1, 1, w - 1, h - 1, self._radius,
                    fill=self._fill, outline=self._border, width=1, tags="bgshape")
        self.tag_lower("bgshape")
        self.itemconfigure(self._win, width=w - 2, height=h - 2)
        self.coords(self._win, 1, 1)


class PillButton(tk.Canvas):
    """A rounded button with hover color and a disabled state."""

    def __init__(self, parent, text, command=None, t=None, kind="ghost",
                 size=9, padx=16, pady=8, radius=None, width=None, height=None,
                 align="center", bold=True):
        self._pb = parent.cget("bg")
        self._t = t
        self._font = tkfont.Font(family=UI_FAMILY, size=size, weight="bold" if bold else "normal")
        self._text = text
        self._command = command
        self._enabled = True
        self._hovering = False
        self._padx = padx
        self._align = align
        self._kind = kind
        self._base, self._fg, self._hover, self._hover_fg = self._styles(kind)
        tw = self._font.measure(text)
        lh = self._font.metrics("linespace")
        self._bh = height or (lh + pady * 2)
        self._bw = width or (tw + padx * 2)
        self._radius = radius if radius is not None else self._bh // 2
        super().__init__(parent, bg=self._pb, width=self._bw, height=self._bh,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._draw()
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Configure>", lambda e: self._draw())

    def _styles(self, kind):
        t = self._t
        table = {
            "primary": (t["accent"], t["on_accent"], t["accent_hover"], t["on_accent"]),
            "ghost": (t["chip"], t["text"], t["hover"], t["text"]),
            "plain": (t["card"], t["muted"], t["hover"], t["text"]),
            "danger": (t["chip"], t["neg"], t["hover"], t["neg"]),
            "success": (t["pos"], t["on_pos"], t["pos_hover"], t["on_pos"]),
            "nav": (t["sidebar"], t["muted"], t["side_hover"], t["text"]),
            "nav_active": (t["accent"], t["on_accent"], t["accent_hover"], t["on_accent"]),
        }
        return table.get(kind, table["ghost"])

    def set_kind(self, kind):
        self._kind = kind
        self._base, self._fg, self._hover, self._hover_fg = self._styles(kind)
        self._draw()

    def set_text(self, text):
        self._text = text
        self._draw()

    def set_enabled(self, flag):
        self._enabled = bool(flag)
        self.configure(cursor="hand2" if self._enabled else "arrow")
        self._draw()

    def _on_enter(self, _e):
        self._hovering = True
        self._draw()

    def _on_leave(self, _e):
        self._hovering = False
        self._draw()

    def _on_click(self, _e):
        if self._enabled and self._command:
            self._command()

    def _draw(self):
        w, h = _wh(self)
        if w <= 1:
            w = self._bw
        if h <= 1:
            h = self._bh
        try:
            self.delete("all")
        except tk.TclError:
            return
        if self._enabled:
            fill = self._hover if self._hovering else self._base
            fg = self._hover_fg if self._hovering else self._fg
        else:
            fill = self._t["chip"]
            fg = self._t["muted"]
        _round_rect(self, 1, 1, w - 1, h - 1, self._radius, fill=fill, outline="")
        if self._align == "w":
            self.create_text(1 + self._padx, h / 2, text=self._text,
                             font=self._font, fill=fg, anchor="w")
        else:
            self.create_text(w / 2, h / 2, text=self._text,
                             font=self._font, fill=fg, anchor="center")


class Chip(tk.Canvas):
    """A small rounded tag. Can show a colored dot at the left."""

    def __init__(self, parent, text, t, fg_key="text", bg_key="chip",
                 border_key="chip_border", dot=None, size=9, bold=False,
                 padx=10, pady=4):
        self._pb = parent.cget("bg")
        self._t = t
        self._font = tkfont.Font(family=UI_FAMILY, size=size, weight="bold" if bold else "normal")
        self._fg = t[fg_key]
        self._bg = t[bg_key]
        self._border = t[border_key] if border_key else self._bg
        self._dot = dot
        self._padx = padx
        self._pady = pady
        super().__init__(parent, bg=self._pb, width=10, height=10, highlightthickness=0, bd=0)
        self.chip_width = 10
        self.set_text(text)

    def set_text(self, text):
        self._text = text
        tw = self._font.measure(text)
        lh = self._font.metrics("linespace")
        dot_w = 12 if self._dot else 0
        self._cw = tw + self._padx * 2 + dot_w
        self._ch = lh + self._pady * 2
        self.chip_width = self._cw
        self.configure(width=self._cw, height=self._ch)
        self._draw()

    def _draw(self):
        try:
            self.delete("all")
        except tk.TclError:
            return
        w, h = self._cw, self._ch
        _round_rect(self, 0, 0, w - 1, h - 1, h / 2,
                    fill=self._bg, outline=self._border, width=1)
        x = self._padx
        if self._dot:
            r = 4
            self.create_oval(x, h / 2 - r, x + 2 * r, h / 2 + r, fill=self._dot, outline="")
            x += 12
        self.create_text(x, h / 2, text=self._text, font=self._font, fill=self._fg, anchor="w")


class ModernBar(tk.Canvas):
    """A rounded progress bar that grows gently from 0 to its value."""

    def __init__(self, parent, t, pct, color, height=10, animate=True):
        self._pb = parent.cget("bg")
        super().__init__(parent, bg=self._pb, width=20, height=height, highlightthickness=0, bd=0)
        self._t = t
        self._pct = max(0.0, min(100.0, float(pct)))
        self._color = color
        self._h = height
        self._animate = animate
        self._shown = 0.0
        self._started = False
        self._steps = 14
        self.bind("<Configure>", self._on_conf)

    def _on_conf(self, _e=None):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        w, _h = _wh(self)
        if w <= 8:
            return
        if not self._started:
            self._started = True
            if self._animate and self._pct > 0:
                self._tick(0)
                return
            self._shown = self._pct
        self._draw()

    def _tick(self, step):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        t = min(1.0, step / self._steps)
        ease = 1 - (1 - t) ** 2
        self._shown = self._pct * ease
        self._draw()
        if step < self._steps:
            self.after(18, lambda: self._tick(step + 1))

    def _draw(self):
        w, _h = _wh(self)
        try:
            if w <= 1 or not self.winfo_exists():
                return
            self.delete("all")
        except tk.TclError:
            return
        h = self._h
        _round_rect(self, 0, 0, w - 1, h - 1, h / 2, fill=self._t["track"], outline="")
        fw = w * self._shown / 100.0
        if fw > 0.5:
            fw = min(w, max(fw, h))
            _round_rect(self, 0, 0, fw - 1, h - 1, h / 2, fill=self._color, outline="")


class MoodScale(tk.Canvas):
    """A small scale from Negative (left) to Positive (right) with a knob.

    The bar order is Negative, Neutral, Mixed, Positive.
    """

    def __init__(self, parent, t, score=0.0, color=None):
        self._pb = parent.cget("bg")
        super().__init__(parent, bg=self._pb, width=20, height=46, highlightthickness=0, bd=0)
        self._t = t
        self._score = max(-1.0, min(1.0, float(score)))
        self._color = color or t["accent"]
        self.bind("<Configure>", lambda e: self._draw())

    def set_score(self, score, color=None):
        self._score = max(-1.0, min(1.0, float(score)))
        if color:
            self._color = color
        self._draw()

    def _draw(self):
        w, h = _wh(self)
        if w <= 1 or h <= 1:
            return
        try:
            self.delete("all")
        except tk.TclError:
            return
        t = self._t
        cy = 15
        bar_h = 10
        gap = 6
        m = 10
        x0 = m
        x1 = w - m
        span = x1 - x0
        segs = [("neg", 0.28), ("neutral", 0.22), ("mixed", 0.22), ("pos", 0.28)]
        x = x0
        for i, (key, frac) in enumerate(segs):
            sw = span * frac - (gap if i < len(segs) - 1 else 0)
            _round_rect(self, x, cy - bar_h / 2, x + sw, cy + bar_h / 2, bar_h / 2,
                        fill=t[key], outline="")
            x += sw + gap
        self.create_text(x0, cy + 21, text="Negative", anchor="w",
                         font=_font(8), fill=t["muted"])
        self.create_text(x0 + span * 0.39, cy + 21, text="Neutral", anchor="center",
                         font=_font(8), fill=t["muted"])
        self.create_text(x0 + span * 0.61, cy + 21, text="Mixed", anchor="center",
                         font=_font(8), fill=t["muted"])
        self.create_text(x1, cy + 21, text="Positive", anchor="e",
                         font=_font(8), fill=t["muted"])
        kx = x0 + ((self._score + 1.0) / 2.0) * span
        r = 11
        self.create_oval(kx - r, cy - r, kx + r, cy + r,
                         fill=t["card"], outline=self._color, width=3)
        r2 = 4
        self.create_oval(kx - r2, cy - r2, kx + r2, cy + r2, fill=self._color, outline="")


class SplitBar(tk.Canvas):
    """A stacked horizontal bar: each part is (percent, color)."""

    def __init__(self, parent, t, parts=None, height=20):
        self._pb = parent.cget("bg")
        super().__init__(parent, bg=self._pb, width=20, height=height, highlightthickness=0, bd=0)
        self._t = t
        self._parts = list(parts or [])
        self._h = height
        self.bind("<Configure>", lambda e: self._draw())

    def set_parts(self, parts):
        self._parts = list(parts or [])
        self._draw()

    def _draw(self):
        w, h = _wh(self)
        if w <= 1 or h <= 1:
            return
        try:
            self.delete("all")
        except tk.TclError:
            return
        t = self._t
        r = h / 2.0
        _round_rect(self, 0, 0, w - 1, h - 1, r, fill=t["track"], outline="")
        active = [(float(p), c) for p, c in self._parts if p and float(p) > 0]
        total = sum(p for p, _ in active)
        if total <= 0:
            return
        gap = 3
        usable = w - gap * (len(active) - 1)
        widths = [usable * (p / total) for p, _ in active]
        # small parts get a minimum visible width, taken from the largest part
        for i in range(len(widths)):
            if widths[i] < h:
                deficit = h - widths[i]
                j = widths.index(max(widths))
                if j != i and widths[j] - deficit >= h:
                    widths[j] -= deficit
                    widths[i] = h
        x = 0.0
        for (_p, c), sw in zip(active, widths):
            _round_rect(self, x, 0, min(w - 1, x + sw - 1), h - 1, r, fill=c, outline="")
            x += sw + gap


class ScrollArea(tk.Frame):
    """A vertical scroll area that shows a scrollbar only when content is too tall."""

    def __init__(self, parent, t):
        super().__init__(parent, bg=t["bg"])
        self._t = t
        self._last = None
        self._vsb_shown = False
        self.canvas = tk.Canvas(self, bg=t["bg"], highlightthickness=0, bd=0, width=20, height=20)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                 style="TM.Vertical.TScrollbar")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.configure(yscrollcommand=self._on_scroll)
        self.inner = tk.Frame(self.canvas, bg=t["bg"])
        self._win = self.canvas.create_window(0, 0, anchor="nw", window=self.inner)
        self.canvas.bind("<Configure>", lambda e: self.refresh())
        self.inner.bind("<Configure>", lambda e: self.refresh())

    def _on_scroll(self, first, last):
        need = not (float(first) <= 0.0 and float(last) >= 1.0)
        if need != self._vsb_shown:
            self._vsb_shown = need
            if need:
                self.vsb.pack(side="right", fill="y", padx=(6, 0))
            else:
                self.vsb.pack_forget()

    def refresh(self):
        w, h = _wh(self.canvas)
        if w <= 1 or h <= 1:
            return
        try:
            req = self.inner.winfo_reqheight()
        except tk.TclError:
            return
        content_h = max(h, req)
        if self._last == (w, content_h):
            return
        self._last = (w, content_h)
        self.canvas.itemconfigure(self._win, width=w, height=content_h)
        self.canvas.configure(scrollregion=(0, 0, w, content_h))


class ThemeToggle(tk.Frame):
    """A pill switch with a label. Click to switch dark/light."""

    def __init__(self, parent, t, is_dark, command):
        self._bg = parent.cget("bg")
        super().__init__(parent, bg=self._bg)
        self._t = t
        self._dark = is_dark
        self._cmd = command
        self._cv = tk.Canvas(self, bg=self._bg, width=46, height=26,
                             highlightthickness=0, bd=0, cursor="hand2")
        self._cv.pack(side="left")
        self._lbl = tk.Label(self, text="Dark mode" if is_dark else "Light mode",
                             font=_font(9), fg=t["muted"], bg=self._bg, cursor="hand2")
        self._lbl.pack(side="left", padx=(10, 0))
        for w in (self._cv, self._lbl):
            w.bind("<Button-1>", self._click)
        self._draw()

    def _click(self, _e=None):
        if self._cmd:
            self._cmd()

    def _draw(self):
        c = self._cv
        c.delete("all")
        t = self._t
        fill = t["accent"] if self._dark else t["track"]
        _round_rect(c, 1, 1, 44, 24, 12, fill=fill, outline=t["card_border"], width=1)
        kx = 32 if self._dark else 14
        c.create_oval(kx - 9, 4, kx + 9, 22, fill=t["knob"], outline="")
        if self._dark:
            # tiny moon cut-out for the dark mode knob
            c.create_oval(kx - 2, 8, kx + 7, 17, fill=fill, outline="")


# ==========================================================
# MAIN APPLICATION
# ==========================================================
class TextMoodApp:
    def __init__(self, root):
        self.root = root
        self.root.title("TextMood — Mood & Review Insight")
        self.root.geometry("1120x840")
        self.root.minsize(1000, 760)

        self.theme_name = "dark"
        self.theme = DARK
        self.current_analysis = None
        self.active_view = "live"
        self.batch_results = None
        self.selected_batch_file = None
        self.batch_default_name = ""
        self.current_report_id = None
        self.link_url = ""
        self.link_platform = "unknown"
        self.link_comments = []
        self.link_csv_path = None
        self.link_busy = False
        self.link_limit = "200"
        self.link_cookie_browser = "None"
        self.link_cookiefile = ""
        self.link_queue = queue.Queue()
        self._last_export_dir = ""

        # Window Icon
        ico_file = resource_path("logo.ico")
        if os.path.exists(ico_file):
            try:
                self.root.iconbitmap(ico_file)
            except Exception:
                pass

        # Logo for Sidebar
        self.logo_img = None
        logo_png_path = resource_path("logo_badge_48.png")
        if os.path.exists(logo_png_path):
            try:
                self.logo_img = tk.PhotoImage(file=logo_png_path)
                self.root.iconphoto(False, self.logo_img)
            except Exception:
                self.logo_img = None

        # Initialize Engines & DB
        try:
            self.vader = SafeSentimentAnalyzer()
            self.engine = UniversalSentimentEngine(vader_analyzer=self.vader)
            self.diagnostics = ReviewDiagnosticsEngine(vader_analyzer=self.vader)
            self.db = TextMoodDatabase()
            self.batch_processor = BatchReviewProcessor()
        except Exception:
            err = traceback.format_exc()
            messagebox.showerror("Initialization Error", f"Failed to initialize TextMood:\n{err}")
            sys.exit(1)

        self._apply_ttk_style()
        self._build_layout()
        self._install_context_menus()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _install_context_menus(self):
        """Right-click menu with Cut / Copy / Paste / Delete / Select All on text boxes."""
        def is_text_widget(w):
            return isinstance(w, (tk.Entry, tk.Text, tk.Spinbox, ttk.Entry, ttk.Combobox))

        def get_selected(w):
            try:
                if isinstance(w, tk.Text):
                    if w.tag_ranges("sel"):
                        return w.get("sel.first", "sel.last")
                    return ""
                if w.selection_present():
                    return w.selection_get()
            except (tk.TclError, AttributeError):
                pass
            return ""

        def delete_selected(w):
            try:
                if isinstance(w, tk.Text):
                    if w.tag_ranges("sel"):
                        w.delete("sel.first", "sel.last")
                elif w.selection_present():
                    w.delete("sel.first", "sel.last")
            except (tk.TclError, AttributeError):
                pass

        def do_cut(w):
            text = get_selected(w)
            if not text:
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            delete_selected(w)

        def do_copy(w):
            text = get_selected(w)
            if not text:
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(text)

        def do_paste(w):
            try:
                text = self.root.clipboard_get()
            except tk.TclError:
                return
            if not text:
                return
            try:
                w.focus_set()
                if isinstance(w, tk.Text):
                    delete_selected(w)
                    w.insert("insert", text)
                else:
                    if w.selection_present():
                        w.delete("sel.first", "sel.last")
                    try:
                        w.insert("insert", text)
                    except tk.TclError:
                        w.insert(tk.END, text)
            except (tk.TclError, AttributeError):
                pass

        def do_delete(w):
            delete_selected(w)

        def do_select_all(w):
            try:
                w.focus_set()
                if isinstance(w, tk.Text):
                    w.tag_add("sel", "1.0", "end-1c")
                    w.mark_set("insert", "end-1c")
                else:
                    w.select_range(0, tk.END)
                    w.icursor(tk.END)
            except (tk.TclError, AttributeError):
                pass

        def do_undo(w):
            try:
                if isinstance(w, tk.Text):
                    w.edit_undo()
                else:
                    w.edit_undo()
            except (tk.TclError, AttributeError):
                pass

        def show_menu(event):
            w = event.widget
            if not is_text_widget(w):
                return
            try:
                w.focus_set()
            except tk.TclError:
                pass
            has_sel = bool(get_selected(w))
            try:
                clip = self.root.clipboard_get()
                has_clip = bool(clip)
            except tk.TclError:
                has_clip = False
            state = "normal" if has_sel else "disabled"
            paste_state = "normal" if has_clip else "disabled"
            menu = tk.Menu(self.root, tearoff=0)
            menu.add_command(label="Undo", command=lambda: do_undo(w))
            menu.add_separator()
            menu.add_command(label="Cut", command=lambda: do_cut(w), state=state)
            menu.add_command(label="Copy", command=lambda: do_copy(w), state=state)
            menu.add_command(label="Paste", command=lambda: do_paste(w), state=paste_state)
            menu.add_command(label="Delete", command=lambda: do_delete(w), state=state)
            menu.add_separator()
            menu.add_command(label="Select All", command=lambda: do_select_all(w))
            try:
                menu.tk_popup(event.x_root, event.y_root)
            finally:
                menu.grab_release()
            return "break"

        self.root.bind_all("<Button-3>", show_menu, add="+")

    def _reset_session_state(self):
        """Drop all temporary data of this session. Saved reports stay."""
        # Analyze Mood
        self.current_analysis = None
        try:
            self.live_input.delete("1.0", tk.END)
        except (tk.TclError, AttributeError):
            pass
        # Batch Import
        self.batch_results = None
        self.selected_batch_file = None
        self.batch_default_name = ""
        try:
            self.batch_input.delete("1.0", tk.END)
        except (tk.TclError, AttributeError):
            pass
        # Link to CSV
        self.link_url = ""
        self.link_platform = "unknown"
        self.link_comments = []
        self.link_csv_path = None
        self.link_busy = False
        try:
            while not self.link_queue.empty():
                self.link_queue.get_nowait()
        except (queue.Empty, AttributeError):
            pass

    def _on_close(self):
        try:
            self._reset_session_state()
        except Exception:
            pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    # ----------------------------------------------------------
    # THEME + STYLES
    # ----------------------------------------------------------
    def _apply_ttk_style(self):
        t = self.theme
        self.root.configure(bg=t["bg"])
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass

        self.style.configure(
            "TM.Treeview",
            background=t["card"], foreground=t["text"], fieldbackground=t["card"],
            rowheight=32, font=_font(9), borderwidth=0, relief="flat",
            bordercolor=t["card_border"], lightcolor=t["card_border"], darkcolor=t["card_border"],
        )
        self.style.map(
            "TM.Treeview",
            background=[("selected", t["accent_soft"])],
            foreground=[("selected", t["text"])],
        )
        self.style.configure(
            "TM.Treeview.Heading",
            background=t["card"], foreground=t["muted"],
            font=_font(8, "bold"), relief="flat", padding=(6, 8), borderwidth=0,
        )
        self.style.map(
            "TM.Treeview.Heading",
            background=[("active", t["card"])],
            foreground=[("active", t["text"])],
        )
        self.style.configure(
            "TM.Vertical.TScrollbar",
            background=t["chip"], troughcolor=t["card"], bordercolor=t["card"],
            darkcolor=t["chip"], lightcolor=t["chip"], arrowcolor=t["muted"],
            relief="flat", arrowsize=12, gripcount=0,
        )
        self.style.map("TM.Vertical.TScrollbar", background=[("active", t["hover"])])
        self.style.configure(
            "TM.TCombobox",
            fieldbackground=t["input"], background=t["chip"], foreground=t["text"],
            arrowcolor=t["muted"], bordercolor=t["card_border"],
            lightcolor=t["card_border"], darkcolor=t["card_border"],
            padding=(10, 6), relief="flat", arrowsize=14,
            selectbackground=t["input"], selectforeground=t["text"],
        )
        self.style.map(
            "TM.TCombobox",
            fieldbackground=[("readonly", t["input"])],
            foreground=[("readonly", t["text"])],
            background=[("active", t["hover"]), ("readonly", t["chip"])],
            selectbackground=[("readonly", t["input"])],
            selectforeground=[("readonly", t["text"])],
            bordercolor=[("focus", t["accent"])],
        )
        self.root.option_add("*TCombobox*Listbox.background", t["card"])
        self.root.option_add("*TCombobox*Listbox.foreground", t["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", t["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", t["on_accent"])
        self.root.option_add("*TCombobox*Listbox.font", _font(9))

    def _toggle_theme(self):
        live_text = ""
        if hasattr(self, "live_input"):
            try:
                live_text = self.live_input.get("1.0", tk.END).strip()
            except tk.TclError:
                live_text = ""
        view = self.active_view
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.theme = LIGHT if self.theme_name == "light" else DARK
        self._rebuild()
        try:
            self.live_input.delete("1.0", tk.END)
            if live_text:
                self.live_input.insert("1.0", live_text)
                self.analyze_live()
            else:
                self._clear_live()
        except tk.TclError:
            pass
        self._switch_view(view)

    def _rebuild(self):
        for w in self.root.winfo_children():
            w.destroy()
        self._apply_ttk_style()
        self._build_layout()

    # ----------------------------------------------------------
    # LAYOUT
    # ----------------------------------------------------------
    def _build_layout(self):
        t = self.theme
        self.root.configure(bg=t["bg"])

        # 1. Left Sidebar
        self.sidebar = tk.Frame(self.root, bg=t["sidebar"], width=236)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Thin divider line on the right of the sidebar
        tk.Frame(self.root, bg=t["card_border"], width=1).pack(side="left", fill="y")

        # Sidebar header (logo + title)
        brand = tk.Frame(self.sidebar, bg=t["sidebar"])
        brand.pack(fill="x", padx=18, pady=(22, 26))
        if self.logo_img:
            tk.Label(brand, image=self.logo_img, bg=t["sidebar"]).pack(side="left", padx=(0, 10))
        brand_txt = tk.Frame(brand, bg=t["sidebar"])
        brand_txt.pack(side="left")
        tk.Label(brand_txt, text="TextMood", font=_font(17, "bold"),
                 fg=t["text"], bg=t["sidebar"]).pack(anchor="w")
        tk.Label(brand_txt, text="Mood & review insight", font=_font(8),
                 fg=t["muted"], bg=t["sidebar"]).pack(anchor="w")

        tk.Label(self.sidebar, text="WORKSPACE", font=_font(7, "bold"),
                 fg=t["muted"], bg=t["sidebar"]).pack(anchor="w", padx=22, pady=(0, 8))

        # Sidebar nav buttons
        self.nav_btns = {}
        nav_items = [
            ("live", "✍  Analyze Mood & Review"),
            ("reports", "▤  Saved Reports"),
            ("batch", "▦  Batch Import"),
            ("link", "🔗  Link to CSV"),
        ]
        for key, label in nav_items:
            btn = PillButton(self.sidebar, label, lambda k=key: self._switch_view(k), t,
                             kind="nav", width=208, height=42, radius=12,
                             align="w", padx=16, size=10)
            btn.pack(padx=14, pady=3)
            self.nav_btns[key] = btn

        # Sidebar footer
        footer = tk.Frame(self.sidebar, bg=t["sidebar"])
        footer.pack(side="bottom", fill="x", padx=20, pady=(0, 16))
        tk.Label(footer, text="TextMood v2.0", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["sidebar"]).pack(anchor="w")
        tk.Label(footer, text="Works offline · your data stays here", font=_font(8),
                 fg=t["muted"], bg=t["sidebar"]).pack(anchor="w")

        # Theme switch card (above the footer)
        tog_card = Card(self.sidebar, t, radius=14)
        tog_card.pack(side="bottom", fill="x", padx=14, pady=(0, 14))
        tog_inner = tk.Frame(tog_card.body, bg=t["card"])
        tog_inner.pack(fill="x", padx=12, pady=10)
        tk.Label(tog_inner, text="APPEARANCE", font=_font(7, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(anchor="w")
        ThemeToggle(tog_inner, t, self.theme_name == "dark", self._toggle_theme).pack(anchor="w", pady=(4, 0))

        # 2. Main Work Area
        self.main_area = tk.Frame(self.root, bg=t["bg"])
        self.main_area.pack(side="right", fill="both", expand=True, padx=24, pady=(14, 14))

        self.view_live = tk.Frame(self.main_area, bg=t["bg"])
        self.view_reports = tk.Frame(self.main_area, bg=t["bg"])
        self.view_batch = tk.Frame(self.main_area, bg=t["bg"])
        self.view_link = tk.Frame(self.main_area, bg=t["bg"])

        self._build_live_view()
        self._build_reports_view()
        self._build_batch_view()
        self._build_link_view()

        self._switch_view("live")

    def _switch_view(self, key):
        self.active_view = key
        for k, btn in self.nav_btns.items():
            btn.set_kind("nav_active" if k == key else "nav")

        self.view_live.pack_forget()
        self.view_reports.pack_forget()
        self.view_batch.pack_forget()
        self.view_link.pack_forget()

        if key == "live":
            self.view_live.pack(fill="both", expand=True)
        elif key == "reports":
            self.view_reports.pack(fill="both", expand=True)
            self._refresh_reports_dropdown()
        elif key == "batch":
            self.view_batch.pack(fill="both", expand=True)
        elif key == "link":
            self.view_link.pack(fill="both", expand=True)

    def _page_header(self, parent, title, subtitle):
        t = self.theme
        hdr = tk.Frame(parent, bg=t["bg"])
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(hdr, text=title, font=_font(18, "bold"), fg=t["text"], bg=t["bg"]).pack(anchor="w")
        tk.Label(hdr, text=subtitle, font=_font(9), fg=t["muted"], bg=t["bg"]).pack(anchor="w")

    def _flow_chips(self, parent, items, max_width, dot_color=None, fg_key="text"):
        """Place chips left to right, and start a new row when the width is full."""
        t = self.theme
        font = tkfont.Font(family=UI_FAMILY, size=9)
        row = None
        used = 0
        for item in items:
            cw = font.measure(str(item)) + 20 + (12 if dot_color else 0)
            if row is None or used + cw > max_width:
                row = tk.Frame(parent, bg=t["card"])
                row.pack(fill="x", anchor="w", pady=(0, 5))
                used = 0
            chip = Chip(row, item, t, fg_key=fg_key, bg_key="chip", border_key="chip_border",
                        dot=dot_color, padx=10, pady=3)
            chip.pack(side="left", padx=(0, 6))
            used += chip.chip_width + 6

    # ----------------------------------------------------------
    # VIEW 1: LIVE MOOD & EMOTION ANALYZER
    # ----------------------------------------------------------
    def _build_live_view(self):
        t = self.theme
        self.live_scroll = ScrollArea(self.view_live, t)
        self.live_scroll.pack(fill="both", expand=True)
        host = self.live_scroll.inner
        self.root.bind_all("<MouseWheel>", self._on_live_wheel)

        self._page_header(host, "Analyze Mood & Review",
                          "Type a thought, message, or review. TextMood shows the mood and the features people talk about.")

        # 1. Input Card
        in_card = Card(host, t, radius=16)
        in_card.pack(fill="x", pady=(0, 12))
        ib = in_card.body

        in_hdr = tk.Frame(ib, bg=t["card"])
        in_hdr.pack(fill="x", padx=18, pady=(10, 6))
        tk.Label(in_hdr, text="YOUR TEXT", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(side="left")
        tk.Label(in_hdr, text="Enter to analyze  ·  Shift + Enter for a new line", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(side="right")

        self.live_input = tk.Text(
            ib, height=3, font=_font(11), bg=t["input"], fg=t["text"],
            insertbackground=t["text"], selectbackground=t["accent"], selectforeground=t["on_accent"],
            relief="flat", wrap="word", padx=14, pady=8,
            highlightthickness=1, highlightbackground=t["card_border"], highlightcolor=t["accent"],
        )
        self.live_input.pack(fill="x", padx=18, pady=(0, 8))
        self.live_input.bind("<Return>", lambda e: (self.analyze_live(), "break")[1])
        self.live_input.bind("<Shift-Return>", self._live_newline)

        btn_bar = tk.Frame(ib, bg=t["card"])
        btn_bar.pack(fill="x", padx=18, pady=(0, 12))
        PillButton(btn_bar, "⚡  Analyze Mood", self.analyze_live, t, kind="primary",
                   padx=18, pady=7, size=9).pack(side="left", padx=(0, 8))
        PillButton(btn_bar, "💾  Save to Report", self._save_current_to_report, t, kind="ghost",
                   padx=14, pady=7, size=9, bold=False).pack(side="left", padx=(0, 8))
        PillButton(btn_bar, "Clear", self._clear_live, t, kind="plain",
                   padx=12, pady=7, size=9, bold=False).pack(side="left")

        # 2. Result Banner (verdict + mood scale)
        banner = Card(host, t, radius=16)
        banner.pack(fill="x", pady=(0, 12))
        bb = banner.body

        row = tk.Frame(bb, bg=t["card"])
        row.pack(fill="x", padx=18, pady=(10, 0))
        self.res_verdict = tk.Label(row, text="😃 POSITIVE", font=_font(18, "bold"),
                                    fg=t["pos"], bg=t["card"])
        self.res_verdict.pack(side="left")
        self.res_theme_badge = Chip(row, "General", t, fg_key="accent_fg", bg_key="accent_soft",
                                    border_key=None, dot=t["accent"], size=8, bold=True, padx=10, pady=5)
        self.res_theme_badge.pack(side="left", padx=(14, 0))

        right = tk.Frame(row, bg=t["card"])
        right.pack(side="right")
        self.res_score_lbl = tk.Label(right, text="+0.64", font=_font(18, "bold"),
                                      fg=t["pos"], bg=t["card"])
        self.res_score_lbl.pack(anchor="e")
        tk.Label(right, text="MOOD SCORE", font=_font(7, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(anchor="e")

        self.mood_scale = MoodScale(bb, t, 0.64, t["pos"])
        self.mood_scale.pack(fill="x", padx=16, pady=(0, 4))

        # 3. Two-column diagnostic body
        body = tk.Frame(host, bg=t["bg"])
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1, uniform="live")
        body.columnconfigure(1, weight=1, uniform="live")
        body.rowconfigure(0, weight=1)

        # Left: Verdict Speech card + Why This Verdict card
        left_col = tk.Frame(body, bg=t["bg"])
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        speech_card = Card(left_col, t, radius=16)
        speech_card.pack(fill="x")
        lb = speech_card.body

        speech_hdr = tk.Frame(lb, bg=t["card"])
        speech_hdr.pack(fill="x", padx=18, pady=(12, 6))
        tk.Label(speech_hdr, text="VERDICT SPEECH", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(side="left")
        self.res_certainty_lbl = tk.Label(speech_hdr, text="", font=_font(8),
                                           fg=t["muted"], bg=t["card"])
        self.res_certainty_lbl.pack(side="right")
        self.res_insight_txt = tk.Label(
            lb, text="", font=_font(10), fg=t["text"], bg=t["card"],
            wraplength=360, justify="left",
        )
        self.res_insight_txt.pack(anchor="w", fill="x", padx=18, pady=(0, 10))
        lb.bind("<Configure>", lambda e: self.res_insight_txt.config(wraplength=max(220, e.width - 36)))

        why_card = Card(left_col, t, radius=16)
        why_card.pack(fill="both", expand=True, pady=(12, 0))
        wb = why_card.body
        tk.Label(wb, text="WHY THIS VERDICT", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 6))
        self.drivers_box = tk.Frame(wb, bg=t["card"])
        self.drivers_box.pack(fill="x", padx=18, pady=(0, 12))

        # Right: Emotion Spectrum (bars)
        right_card = Card(body, t, radius=16)
        right_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        rb = right_card.body

        emo_hdr = tk.Frame(rb, bg=t["card"])
        emo_hdr.pack(fill="x", padx=18, pady=(12, 8))
        tk.Label(emo_hdr, text="📊  EMOTION SPECTRUM", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(side="left")
        tk.Label(emo_hdr, text="share of mood", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(side="right")

        self.emotions_chart_box = tk.Frame(rb, bg=t["card"])
        self.emotions_chart_box.pack(fill="both", expand=True, padx=18, pady=(0, 10))

        # 3b. Charts: each chart in its own card
        def _chart_card(parent, col, title, color_key="muted", padx=(0, 0)):
            card = Card(parent, t, radius=16)
            card.grid(row=0, column=col, sticky="nsew", padx=padx)
            body_c = card.body
            tk.Label(body_c, text=title, font=_font(8, "bold"), fg=t[color_key],
                     bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
            return body_c

        ch_row = tk.Frame(host, bg=t["bg"])
        ch_row.pack(fill="x", pady=(12, 0))
        for c in range(3):
            ch_row.columnconfigure(c, weight=1, uniform="livechart")
        pcol = _chart_card(ch_row, 0, "MOOD SHARE", padx=(0, 6))
        self.live_pie = PieChart(pcol, t, height=150, total_word="features")
        self.live_pie.pack(fill="x", padx=6, pady=(0, 8))
        hcol = _chart_card(ch_row, 1, "MOOD HISTOGRAM", padx=(6, 6))
        self.live_hist = HistogramChart(hcol, t, height=150)
        self.live_hist.pack(fill="x", padx=6, pady=(0, 8))
        dcol = _chart_card(ch_row, 2, "FEATURE MOOD", padx=(6, 0))
        self.live_feature_dots = FeatureDotChart(dcol, t, height=150)
        self.live_feature_dots.pack(fill="x", padx=6, pady=(0, 8))

        bar_row = tk.Frame(host, bg=t["bg"])
        bar_row.pack(fill="x", pady=(12, 0))
        bar_row.columnconfigure(0, weight=1, uniform="livebar")
        bar_row.columnconfigure(1, weight=1, uniform="livebar")
        lbars = _chart_card(bar_row, 0, "LIKED FEATURES", "pos", padx=(0, 6))
        self.live_liked_bars = HBarChart(lbars, t, height=120, color=t["pos"])
        self.live_liked_bars.pack(fill="x", padx=6, pady=(0, 8))
        dbars = _chart_card(bar_row, 1, "DISLIKED FEATURES", "neg", padx=(6, 0))
        self.live_disliked_bars = HBarChart(dbars, t, height=120, color=t["neg"])
        self.live_disliked_bars.pack(fill="x", padx=6, pady=(0, 8))

        # 4. Feature Feedback (what people like and do not like)
        feat_card = Card(host, t, radius=16)
        feat_card.pack(fill="x", pady=(12, 0))
        fb = feat_card.body
        tk.Label(fb, text="FEATURE FEEDBACK",
                 font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(anchor="w", padx=18, pady=(10, 6))
        self.feature_box = tk.Frame(fb, bg=t["card"])
        self.feature_box.pack(fill="x", padx=18, pady=(0, 10))

        # Start clean: empty input and READY state
        self._clear_live()

    def _on_live_wheel(self, event):
        scroll_map = {
            "live": ("view_live", "live_scroll"),
            "batch": ("view_batch", "batch_scroll"),
            "reports": ("view_reports", "report_scroll"),
        }
        item = scroll_map.get(self.active_view)
        if not item:
            return
        view_attr, scroll_attr = item
        scroll = getattr(self, scroll_attr, None)
        if scroll is None:
            return
        try:
            w = self.root.winfo_containing(event.x_root, event.y_root)
        except (tk.TclError, KeyError):
            return
        view = getattr(self, view_attr)
        if w is None or not str(w).startswith(str(view)):
            return
        if isinstance(w, (ttk.Treeview, tk.Text, ttk.Combobox)):
            return
        if scroll._vsb_shown:
            scroll.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _verdict_color(self, verdict):
        t = self.theme
        if verdict == "POSITIVE":
            return t["pos"]
        if verdict == "NEGATIVE":
            return t["neg"]
        if verdict == "MIXED":
            return t["mixed"]
        if verdict == "UNSUPPORTED":
            return t["muted"]
        return t["neutral"]

    @staticmethod
    def _verdict_emoji(verdict):
        return {"POSITIVE": "😃", "MIXED": "⚖️", "NEUTRAL": "😐",
                "NEGATIVE": "😔", "UNSUPPORTED": "🌐"}.get(verdict, "😐")

    def _emotion_color(self, emo_name):
        t = self.theme
        if emo_name in ("Joy", "Peace", "Trust"):
            return t["pos"]
        if emo_name in ("Anger", "Sadness", "Fear"):
            return t["neg"]
        return t["accent"]

    def _placeholder(self, parent, text):
        tk.Label(parent, text=text, font=_font(9), fg=self.theme["muted"],
                 bg=self.theme["card"]).pack(anchor="w")

    def _live_newline(self, event=None):
        self.live_input.insert("insert", "\n")
        self.live_input.see("insert")
        return "break"

    def analyze_live(self):
        text = self.live_input.get("1.0", tk.END).strip()
        if not text:
            return

        res = self.engine.analyze_text(text)
        if not res:
            return

        self.current_analysis = res
        t = self.theme
        compound = res["overall_compound"]
        verdict = res["verdict_badge"]
        color = self._verdict_color(verdict)
        sign = "+" if compound > 0 else ""

        # Update Banner
        if res.get("language_ok", True):
            self.res_verdict.config(text=f"{self._verdict_emoji(verdict)} {verdict}",
                                    fg=color, font=_font(18, "bold"))
            self.res_theme_badge.set_text(res["theme"])
            self.res_score_lbl.config(text=f"{sign}{compound:.2f}", fg=color)
            self.mood_scale.set_score(compound, color)
        else:
            self.res_verdict.config(text="🌐  LANGUAGE NOT SUPPORTED",
                                    fg=t["muted"], font=_font(14, "bold"))
            self.res_theme_badge.set_text("English only")
            self.res_score_lbl.config(text="—", fg=t["muted"])
            self.mood_scale.set_score(0.0, t["muted"])

        # Update Tone Insight
        self.res_insight_txt.config(text=res["insight_summary"])
        if res.get("language_ok", True) and res.get("certainty"):
            self.res_certainty_lbl.config(text=f"Certainty: {res['certainty']}")
        else:
            self.res_certainty_lbl.config(text="")

        # Update Why summary (features, never trigger words)
        self._render_drivers(res)

        # Update Emotion Bars
        self._render_emotions(res)

        # Update Feature Feedback
        feats = {"likes": res.get("likes", []), "neutrals": res.get("neutrals", []),
                 "dislikes": res.get("dislikes", [])}
        res["liked"] = ", ".join(x["aspect"] for x in feats["likes"])
        res["disliked"] = ", ".join(x["aspect"] for x in feats["dislikes"])
        self._render_features(feats)
        self._render_live_charts(res)

        # Let the live page grow or scroll if the content is now taller
        if hasattr(self, "live_scroll"):
            self.live_scroll.canvas.yview_moveto(0.0)
            self.live_scroll.refresh()

    def _render_live_charts(self, res):
        t = self.theme
        likes = res.get("likes", [])
        neutrals = res.get("neutrals", [])
        dislikes = res.get("dislikes", [])
        self.live_pie.set_data([
            ("Disliked", len(dislikes), t["neg"]),
            ("Neutral", len(neutrals), t["neutral"]),
            ("Liked", len(likes), t["pos"]),
        ])
        pts = []
        for item in likes:
            pts.append((item.get("aspect", ""), abs(float(item.get("score", 0.6) or 0.6)) or 0.35))
        for item in dislikes:
            pts.append((item.get("aspect", ""), -abs(float(item.get("score", 0.6) or 0.6)) or -0.35))
        for item in neutrals:
            pts.append((item.get("aspect", ""), 0.0))
        self.live_feature_dots.set_data(pts)
        self.live_hist.set_verdicts([res.get("verdict_badge", "NEUTRAL")])
        self.live_liked_bars.set_data([(x.get("aspect", ""), 1) for x in likes], color=t["pos"])
        self.live_disliked_bars.set_data([(x.get("aspect", ""), 1) for x in dislikes], color=t["neg"])

    def _render_drivers(self, res):
        """Show why the verdict is what it is, using features only."""
        t = self.theme
        for w in self.drivers_box.winfo_children():
            w.destroy()

        if not res.get("language_ok", True):
            self._placeholder(self.drivers_box, "—")
            return

        verdict = res.get("verdict_badge")
        likes = [x["aspect"] for x in res.get("likes", []) if x.get("aspect")]
        dislikes = [x["aspect"] for x in res.get("dislikes", []) if x.get("aspect")]
        neutrals = [x["aspect"] for x in res.get("neutrals", []) if x.get("aspect")]
        generic = {"General Experience", "Positive Part", "Negative Part"}
        likes_shown = [x for x in likes if x not in generic]
        dislikes_shown = [x for x in dislikes if x not in generic]
        neutrals_shown = [x for x in neutrals if x not in generic]

        if verdict == "MIXED":
            tk.Label(self.drivers_box,
                     text="Why mixed: the text likes some parts and is not happy with other parts.",
                     font=_font(9), fg=t["text"], bg=t["card"], wraplength=300,
                     justify="left").pack(anchor="w", pady=(0, 8))
            if not likes_shown and not dislikes_shown:
                tk.Label(self.drivers_box, text="The good and bad parts are in the same text.",
                         font=_font(9), fg=t["muted"], bg=t["card"], wraplength=300,
                         justify="left").pack(anchor="w")
        elif verdict == "POSITIVE":
            if not likes_shown:
                self._placeholder(self.drivers_box, "The whole text feels positive.")
        elif verdict == "NEGATIVE":
            if not dislikes_shown:
                self._placeholder(self.drivers_box, "The whole text feels negative.")
        else:
            if not neutrals_shown and not likes_shown and not dislikes_shown:
                self._placeholder(self.drivers_box, "No clear liked or not-liked parts.")
                return

        if likes_shown:
            tk.Label(self.drivers_box, text="LIKES", font=_font(8, "bold"),
                     fg=t["pos"], bg=t["card"]).pack(anchor="w", pady=(0, 6))
            self._flow_chips(self.drivers_box, likes_shown[:8], 300, dot_color=t["pos"])
        if dislikes_shown:
            tk.Label(self.drivers_box, text="NOT LIKED", font=_font(8, "bold"),
                     fg=t["neg"], bg=t["card"]).pack(anchor="w", pady=(8 if likes_shown else 0, 6))
            self._flow_chips(self.drivers_box, dislikes_shown[:8], 300, dot_color=t["neg"])
        if neutrals_shown and verdict != "MIXED":
            tk.Label(self.drivers_box, text="NEUTRAL", font=_font(8, "bold"),
                     fg=t["neutral"], bg=t["card"]).pack(
                         anchor="w", pady=(8 if (likes_shown or dislikes_shown) else 0, 6))
            self._flow_chips(self.drivers_box, neutrals_shown[:8], 300, dot_color=t["neutral"])

        if verdict == "MIXED":
            if likes_shown and not dislikes_shown:
                tk.Label(self.drivers_box, text="The negative part has no clear feature name.",
                         font=_font(8), fg=t["muted"], bg=t["card"]).pack(anchor="w", pady=(4, 0))
            elif dislikes_shown and not likes_shown:
                tk.Label(self.drivers_box, text="The positive part has no clear feature name.",
                         font=_font(8), fg=t["muted"], bg=t["card"]).pack(anchor="w", pady=(4, 0))

    def _render_emotions(self, res):
        t = self.theme
        for w in self.emotions_chart_box.winfo_children():
            w.destroy()

        emotions = res.get("emotions") or []
        if not emotions:
            tk.Label(self.emotions_chart_box,
                     text="No clear emotion found in this text.\nThe bars stay empty when the mood is neutral or not clear.",
                     font=_font(9), fg=t["muted"], bg=t["card"], justify="center").pack(expand=True, pady=20)
            return

        for emo_name, val in emotions:
            color = self._emotion_color(emo_name)
            row = tk.Frame(self.emotions_chart_box, bg=t["card"])
            row.pack(fill="x", pady=4)
            tk.Label(row, text=emo_name, font=_font(9), fg=t["text"], bg=t["card"],
                     width=10, anchor="w").pack(side="left")
            try:
                pct_txt = f"{int(round(float(val)))}%"
            except (TypeError, ValueError):
                pct_txt = f"{val}%"
            tk.Label(row, text=pct_txt, font=_font(9, "bold"), fg=color, bg=t["card"],
                     width=4, anchor="e").pack(side="right", padx=(10, 0))
            bar = ModernBar(row, t, val, color, height=10)
            bar.pack(side="left", fill="x", expand=True)

    def _render_features(self, feats):
        t = self.theme
        for w in self.feature_box.winfo_children():
            w.destroy()

        groups = [
            ("Liked", [x["aspect"] for x in feats["likes"]], t["pos"]),
            ("Neutral", [x["aspect"] for x in feats["neutrals"]], t["neu"]),
            ("Not liked", [x["aspect"] for x in feats["dislikes"]], t["neg"]),
        ]
        for c in range(3):
            self.feature_box.columnconfigure(c, weight=1, uniform="feat")

        for col, (title, names, color) in enumerate(groups):
            colf = tk.Frame(self.feature_box, bg=t["card"])
            colf.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 20, 0))
            head = tk.Frame(colf, bg=t["card"])
            head.pack(fill="x", anchor="w", pady=(0, 6))
            dot = tk.Canvas(head, width=10, height=10, bg=t["card"], highlightthickness=0, bd=0)
            dot.create_oval(1, 1, 9, 9, fill=color, outline="")
            dot.pack(side="left", padx=(0, 6))
            tk.Label(head, text=title, font=_font(9, "bold"), fg=color, bg=t["card"]).pack(side="left")
            if names:
                self._flow_chips(colf, names, 200)
            else:
                tk.Label(colf, text="—", font=_font(9), fg=t["muted"], bg=t["card"]).pack(anchor="w")

    def _clear_live(self):
        t = self.theme
        self.live_input.delete("1.0", tk.END)
        self.current_analysis = None
        self.res_verdict.config(text="⚖️ READY", fg=t["muted"], font=_font(18, "bold"))
        self.res_theme_badge.set_text("General")
        self.res_score_lbl.config(text="0.00", fg=t["muted"])
        self.mood_scale.set_score(0.0, t["muted"])
        self.res_insight_txt.config(text="Type any text above and press Enter.")
        self.res_certainty_lbl.config(text="")

        for w in self.drivers_box.winfo_children():
            w.destroy()
        self._placeholder(self.drivers_box, "—")

        for w in self.emotions_chart_box.winfo_children():
            w.destroy()
        tk.Label(self.emotions_chart_box, text="Emotion bars will appear here.",
                 font=_font(9), fg=t["muted"], bg=t["card"]).pack(expand=True, pady=20)

        for w in self.feature_box.winfo_children():
            w.destroy()
        self._placeholder(self.feature_box, "—")
        if hasattr(self, "live_pie"):
            self.live_pie.set_data([])
            self.live_hist.set_verdicts([])
            self.live_feature_dots.set_data([])
            self.live_liked_bars.set_data([])
            self.live_disliked_bars.set_data([])
        if hasattr(self, "live_scroll"):
            self.live_scroll.canvas.yview_moveto(0.0)
            self.live_scroll.refresh()

    # ----------------------------------------------------------
    # SAVE / EXPORT HELPERS
    # ----------------------------------------------------------
    def _ask_report_target(self, question):
        """Ask for a report name. Returns (report_id, report_name) or (None, None)."""
        reports = self.db.get_reports()
        names = [r["name"] for r in reports]
        rep_name = simpledialog.askstring(
            "Save to Report",
            f"{question}\nExisting reports: {', '.join(names)}\n(Or type a new report name):"
        )
        if not rep_name or not rep_name.strip():
            return None, None

        rep_name = rep_name.strip()
        for r in reports:
            if r["name"].lower() == rep_name.lower():
                return r["id"], r["name"]

        try:
            return self.db.create_report(rep_name), rep_name
        except Exception as e:
            messagebox.showerror("Save Failed", str(e))
            return None, None

    @staticmethod
    def _safe_csv_name(name):
        name = re.sub(r'[\\/:*?"<>|]+', "_", name or "").strip().strip(".")
        return name or "report"

    def _ask_save_csv_path(self, title, default_name):
        """Small save box (folder + file name). Returns a full path or None."""
        t = self.theme
        result = {"path": None}
        default_dir = self._last_export_dir
        if not default_dir or not os.path.isdir(default_dir):
            docs = os.path.join(os.path.expanduser("~"), "Documents")
            default_dir = docs if os.path.isdir(docs) else os.path.expanduser("~")

        top = tk.Toplevel(self.root)
        top.title(title)
        top.geometry("580x270")
        top.configure(bg=t["card"])
        top.resizable(False, False)
        try:
            top.transient(self.root)
        except tk.TclError:
            pass

        pad = tk.Frame(top, bg=t["card"])
        pad.pack(fill="both", expand=True, padx=20, pady=16)

        def make_entry(parent, var):
            return tk.Entry(
                parent, textvariable=var, font=_font(10), bg=t["input"], fg=t["text"],
                insertbackground=t["text"], selectbackground=t["accent"], selectforeground=t["on_accent"],
                relief="flat", highlightthickness=1, highlightbackground=t["card_border"],
                highlightcolor=t["accent"],
            )

        tk.Label(pad, text="FOLDER", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(anchor="w")
        f_row = tk.Frame(pad, bg=t["card"])
        f_row.pack(fill="x", pady=(4, 12))
        folder_var = tk.StringVar(value=default_dir)
        f_entry = make_entry(f_row, folder_var)
        f_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

        def browse():
            d = filedialog.askdirectory(title="Choose Folder", initialdir=folder_var.get() or default_dir)
            if d:
                folder_var.set(d)

        PillButton(f_row, "Browse…", browse, t, kind="ghost", padx=10, pady=6, size=8).pack(side="left")

        tk.Label(pad, text="FILE NAME", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(anchor="w")
        name_var = tk.StringVar(value=default_name)
        n_entry = make_entry(pad, name_var)
        n_entry.pack(fill="x", pady=(4, 4), ipady=6)
        tk.Label(pad, text="If this file already exists, it will be replaced.", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(anchor="w")

        err_lbl = tk.Label(pad, text="", font=_font(8), fg=t["neg"], bg=t["card"])
        err_lbl.pack(anchor="w")

        def save():
            folder = folder_var.get().strip().strip('"')
            name = name_var.get().strip()
            if not folder or not os.path.isdir(folder):
                err_lbl.config(text="This folder does not exist. Choose a folder that exists.")
                return
            if not name:
                err_lbl.config(text="Type a file name.")
                return
            if name in (".", "..") or "/" in name or "\\" in name or ":" in name:
                err_lbl.config(text="The file name cannot contain / \\ or : . Type only a name.")
                return
            name = self._safe_csv_name(name)
            if not name.lower().endswith(".csv"):
                name += ".csv"
            result["path"] = os.path.join(folder, name)
            self._last_export_dir = folder
            top.destroy()

        btns = tk.Frame(pad, bg=t["card"])
        btns.pack(fill="x", side="bottom", pady=(10, 0))
        PillButton(btns, "Save CSV", save, t, kind="primary", padx=16, pady=7, size=9).pack(side="right")
        PillButton(btns, "Cancel", top.destroy, t, kind="ghost", padx=14, pady=7,
                   size=9).pack(side="right", padx=(0, 8))
        top.bind("<Return>", lambda e: (save(), "break")[1])
        top.bind("<Escape>", lambda e: top.destroy())
        n_entry.focus_set()
        n_entry.select_range(0, tk.END)
        try:
            top.grab_set()
        except tk.TclError:
            pass
        self.root.wait_window(top)
        return result["path"]

    def _write_csv_file(self, out_f, write_to_path):
        """Write the CSV to a temp file, then replace the target in one step.
        Works when the target exists or was deleted. Never fails silently."""
        tmp_f = out_f + ".tmp"
        try:
            ok = write_to_path(tmp_f)
            if ok is False:
                try:
                    if os.path.exists(tmp_f):
                        os.remove(tmp_f)
                except OSError:
                    pass
                messagebox.showinfo("Nothing to Export", "There is no data to export.")
                return False
            os.replace(tmp_f, out_f)
            if not os.path.exists(out_f) or os.path.getsize(out_f) <= 0:
                messagebox.showerror("Export Failed", f"The file could not be saved:\n{out_f}")
                return False
            return True
        except OSError as e:
            try:
                if os.path.exists(tmp_f):
                    os.remove(tmp_f)
            except OSError:
                pass
            messagebox.showerror(
                "Export Failed",
                f"Could not write the CSV file:\n{out_f}\n\n{e}\n\n"
                "If the file is open in Excel or another app, close it and try again."
            )
            return False

    def _save_current_to_report(self):
        if not self.current_analysis:
            messagebox.showinfo("Nothing to Save", "Please analyze a piece of text first.")
            return

        target_id, rep_name = self._ask_report_target("Save this analysis into which report?")
        if not target_id:
            return
        try:
            self.db.add_entry(target_id, self.current_analysis)
        except Exception as e:
            messagebox.showerror("Save Failed", str(e))
            return
        messagebox.showinfo("Saved", f"Analysis saved to report '{rep_name}'!")

    # ----------------------------------------------------------
    # VIEW 2: SAVED REPORTS
    # ----------------------------------------------------------
    def _build_reports_view(self):
        t = self.theme

        self.report_scroll = ScrollArea(self.view_reports, t)
        self.report_scroll.pack(fill="both", expand=True)
        host = self.report_scroll.inner
        self._page_header(host, "Saved Reports",
                          "Group your saved analyses. See the mood and the top features at a glance.")

        # Top bar card
        top_card = Card(host, t, radius=16)
        top_card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(top_card.body, bg=t["card"])
        row.pack(fill="x", padx=18, pady=12)

        tk.Label(row, text="REPORT", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(side="left", padx=(0, 10))

        self.rep_selector_var = tk.StringVar()
        self.rep_dropdown = ttk.Combobox(row, textvariable=self.rep_selector_var, state="readonly",
                                         width=26, style="TM.TCombobox", font=_font(9))
        self.rep_dropdown.pack(side="left", ipady=2)
        self.rep_dropdown.bind("<<ComboboxSelected>>", lambda e: self._load_selected_report())

        PillButton(row, "＋  New Report", self._create_new_report_dialog, t, kind="primary",
                   padx=14, pady=7, size=9).pack(side="left", padx=(10, 6))
        PillButton(row, "Delete", self._delete_current_report, t, kind="danger",
                   padx=12, pady=7, size=9, bold=False).pack(side="left")
        PillButton(row, "⬇  Export CSV", self._export_current_report, t, kind="ghost",
                   padx=14, pady=7, size=9, bold=False).pack(side="right")

        # Hero metric cards
        hero = tk.Frame(host, bg=t["bg"])
        hero.pack(fill="x", pady=(0, 12))
        for c in range(5):
            hero.columnconfigure(c, weight=1, uniform="hero")

        self.card_total = self._metric_card(hero, 0, "Total Entries", "0", t["on_accent"], filled=True)
        self.card_neg = self._metric_card(hero, 1, "Negative", "0%", t["neg"])
        self.card_neu = self._metric_card(hero, 2, "Neutral", "0%", t["neutral"])
        self.card_mix = self._metric_card(hero, 3, "Mixed", "0%", t["mixed"])
        self.card_pos = self._metric_card(hero, 4, "Positive", "0%", t["pos"], last=True)

        # Full verdict speech for the whole report
        speech_card = Card(host, t, radius=16)
        speech_card.pack(fill="x", pady=(0, 12))
        spb = speech_card.body
        tk.Label(spb, text="REPORT VERDICT SPEECH", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 4))
        self.report_speech_lbl = tk.Label(spb, text="", font=_font(10), fg=t["text"],
                                          bg=t["card"], justify="left", wraplength=900)
        self.report_speech_lbl.pack(anchor="w", fill="x", padx=18, pady=(0, 12))
        spb.bind("<Configure>",
                 lambda e: self.report_speech_lbl.config(wraplength=max(300, e.width - 36)))

        # Charts row: mood split + top features
        charts = tk.Frame(host, bg=t["bg"])
        charts.pack(fill="x", pady=(0, 12))
        charts.columnconfigure(0, weight=2, uniform="charts")
        charts.columnconfigure(1, weight=3, uniform="charts")
        charts.rowconfigure(0, weight=1)

        # Left: mood split
        c1 = Card(charts, t, radius=16)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        b1 = c1.body
        tk.Label(b1, text="MOOD SPLIT", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(
            anchor="w", padx=18, pady=(14, 12))
        self.report_split_bar = SplitBar(b1, t, [])
        self.report_split_bar.pack(fill="x", padx=18)
        legend = tk.Frame(b1, bg=t["card"])
        legend.pack(fill="x", padx=18, pady=(12, 14))
        self.leg_neg = tk.Label(legend, text="● Negative 0%", font=_font(7, "bold"), fg=t["neg"], bg=t["card"])
        self.leg_neg.pack(side="left", padx=(0, 8))
        self.leg_neu = tk.Label(legend, text="● Neutral 0%", font=_font(7, "bold"), fg=t["neutral"], bg=t["card"])
        self.leg_neu.pack(side="left", padx=(0, 8))
        self.leg_mix = tk.Label(legend, text="● Mixed 0%", font=_font(7, "bold"), fg=t["mixed"], bg=t["card"])
        self.leg_mix.pack(side="left", padx=(0, 8))
        self.leg_pos = tk.Label(legend, text="● Positive 0%", font=_font(7, "bold"), fg=t["pos"], bg=t["card"])
        self.leg_pos.pack(side="left")

        # Right: top features
        c2 = Card(charts, t, radius=16)
        c2.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        b2 = c2.body
        tk.Label(b2, text="TOP FEATURES", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(
            anchor="w", padx=18, pady=(14, 10))
        cols = tk.Frame(b2, bg=t["card"])
        cols.pack(fill="x", padx=18, pady=(0, 14))
        cols.columnconfigure(0, weight=1, uniform="top")
        cols.columnconfigure(1, weight=1, uniform="top")

        likes_col = tk.Frame(cols, bg=t["card"])
        likes_col.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        tk.Label(likes_col, text="Most liked", font=_font(9, "bold"), fg=t["pos"], bg=t["card"]).pack(
            anchor="w", pady=(0, 6))
        self.top_likes_box = tk.Frame(likes_col, bg=t["card"])
        self.top_likes_box.pack(fill="x")

        dislikes_col = tk.Frame(cols, bg=t["card"])
        dislikes_col.grid(row=0, column=1, sticky="nsew", padx=(14, 0))
        tk.Label(dislikes_col, text="Most disliked", font=_font(9, "bold"), fg=t["neg"], bg=t["card"]).pack(
            anchor="w", pady=(0, 6))
        self.top_dislikes_box = tk.Frame(dislikes_col, bg=t["card"])
        self.top_dislikes_box.pack(fill="x")

        # Visual charts: pie (mood share), histogram (scores), dot chart (each entry)
        viz = tk.Frame(host, bg=t["bg"])
        viz.pack(fill="x", pady=(0, 12))
        for c in range(3):
            viz.columnconfigure(c, weight=1, uniform="viz")
        v1 = Card(viz, t, radius=16)
        v1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        vb1 = v1.body
        tk.Label(vb1, text="MOOD SHARE", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
        self.report_pie = PieChart(vb1, t, height=160, total_word="entries")
        self.report_pie.pack(fill="x", padx=6, pady=(0, 8))
        v2 = Card(viz, t, radius=16)
        v2.grid(row=0, column=1, sticky="nsew", padx=6)
        vb2 = v2.body
        tk.Label(vb2, text="MOOD HISTOGRAM", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
        self.report_hist = HistogramChart(vb2, t, height=160)
        self.report_hist.pack(fill="x", padx=6, pady=(0, 8))
        v3 = Card(viz, t, radius=16)
        v3.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        vb3 = v3.body
        tk.Label(vb3, text="REVIEW DOT CHART", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
        self.report_dots = DotPlot(vb3, t, height=160)
        self.report_dots.pack(fill="x", padx=6, pady=(0, 8))

        # Bar charts: top liked / disliked features in this report
        bar_row = tk.Frame(host, bg=t["bg"])
        bar_row.pack(fill="x", pady=(0, 12))
        bar_row.columnconfigure(0, weight=1, uniform="repbar")
        bar_row.columnconfigure(1, weight=1, uniform="repbar")
        rb1 = Card(bar_row, t, radius=16)
        rb1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        rbb1 = rb1.body
        tk.Label(rbb1, text="LIKED FEATURES", font=_font(8, "bold"),
                 fg=t["pos"], bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
        self.report_liked_bars = HBarChart(rbb1, t, height=140, color=t["pos"])
        self.report_liked_bars.pack(fill="x", padx=6, pady=(0, 8))
        rb2 = Card(bar_row, t, radius=16)
        rb2.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        rbb2 = rb2.body
        tk.Label(rbb2, text="DISLIKED FEATURES", font=_font(8, "bold"),
                 fg=t["neg"], bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
        self.report_disliked_bars = HBarChart(rbb2, t, height=140, color=t["neg"])
        self.report_disliked_bars.pack(fill="x", padx=6, pady=(0, 8))

        # Entries history table
        tbl_card = Card(host, t, radius=16)
        tbl_card.pack(fill="both", expand=True)
        tb = tbl_card.body

        t_hdr = tk.Frame(tb, bg=t["card"])
        t_hdr.pack(fill="x", padx=18, pady=(14, 8))
        tk.Label(t_hdr, text="SAVED ENTRIES", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(side="left")
        tk.Label(t_hdr, text="Double-click a row to see the full text", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(side="right")

        tree_f = tk.Frame(tb, bg=t["card"])
        tree_f.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        self.rep_tree = ttk.Treeview(
            tree_f, style="TM.Treeview", height=7,
            columns=("id", "date", "verdict", "score", "emotion", "theme", "text"), show="headings")
        self.rep_tree.heading("id", text="#")
        self.rep_tree.heading("date", text="Date")
        self.rep_tree.heading("verdict", text="Verdict")
        self.rep_tree.heading("score", text="Score")
        self.rep_tree.heading("emotion", text="Emotion")
        self.rep_tree.heading("theme", text="Theme")
        self.rep_tree.heading("text", text="Text Preview")

        self.rep_tree.column("id", width=32, anchor="center", stretch=False)
        self.rep_tree.column("date", width=120, anchor="center", stretch=False)
        self.rep_tree.column("verdict", width=80, anchor="center", stretch=False)
        self.rep_tree.column("score", width=55, anchor="center", stretch=False)
        self.rep_tree.column("emotion", width=88, anchor="w", stretch=False)
        self.rep_tree.column("theme", width=112, anchor="w", stretch=False)
        self.rep_tree.column("text", width=250, anchor="w")

        sb = ttk.Scrollbar(tree_f, orient="vertical", command=self.rep_tree.yview,
                           style="TM.Vertical.TScrollbar")
        self.rep_tree.configure(yscrollcommand=sb.set)
        self.rep_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.rep_tree.bind("<Double-1>", self._on_report_tree_click)

    def _metric_card(self, parent, col, title, value, color, filled=False, last=False):
        t = self.theme
        card = Card(parent, t, radius=16,
                    fill_key="accent" if filled else "card",
                    border_key=None if filled else "card_border")
        card.grid(row=0, column=col, sticky="nsew",
                  padx=(0 if col == 0 else 6, 0 if last else 6))
        bg = t["accent"] if filled else t["card"]
        inner = tk.Frame(card.body, bg=bg)
        inner.pack(fill="x", padx=16, pady=12)
        tk.Label(inner, text=title.upper(), font=_font(8, "bold"),
                 fg="#dbe1ff" if filled else t["muted"], bg=bg).pack(anchor="w")
        v = tk.Label(inner, text=value, font=_font(20, "bold"),
                     fg="#ffffff" if filled else color, bg=bg)
        v.pack(anchor="w", pady=(2, 0))
        return v

    def _fill_top_list(self, box, items, color, empty_text):
        t = self.theme
        for w in box.winfo_children():
            w.destroy()
        if not items:
            tk.Label(box, text=empty_text, font=_font(8), fg=t["muted"], bg=t["card"]).pack(anchor="w")
            return
        mx = max(c for _, c in items)
        for name, count in items:
            row = tk.Frame(box, bg=t["card"])
            row.pack(fill="x", pady=3)
            tk.Label(row, text=_short(name, 16), font=_font(8), fg=t["text"], bg=t["card"],
                     width=16, anchor="w").pack(side="left")
            tk.Label(row, text=str(count), font=_font(8, "bold"), fg=t["muted"], bg=t["card"],
                     width=2, anchor="e").pack(side="right")
            bar = ModernBar(row, t, count / mx * 100.0, color, height=8, animate=False)
            bar.pack(side="left", fill="x", expand=True, padx=6)

    def _refresh_reports_dropdown(self):
        reports = self.db.get_reports()
        names = [f"{r['name']} ({r['count']} items)" for r in reports]
        self.rep_dropdown["values"] = names
        if not reports:
            self.current_report_id = None
            self.rep_dropdown.set("")
            self.card_total.config(text="0")
            self.card_pos.config(text="0%")
            self.card_mix.config(text="0%")
            self.card_neu.config(text="0%")
            self.card_neg.config(text="0%")
            self.report_split_bar.set_parts([])
            self.leg_pos.config(text="● Positive 0%")
            self.leg_mix.config(text="● Mixed 0%")
            self.leg_neu.config(text="● Neutral 0%")
            self.leg_neg.config(text="● Negative 0%")
            self._fill_top_list(self.top_likes_box, [], self.theme["pos"], "No liked features yet.")
            self._fill_top_list(self.top_dislikes_box, [], self.theme["neg"], "No disliked features yet.")
            self.report_speech_lbl.config(
                text="Save an analysis or a batch to a report to see the full verdict speech here.",
                fg=self.theme["muted"])
            if hasattr(self, "report_pie"):
                self.report_pie.set_data([])
                self.report_hist.set_verdicts([])
                self.report_dots.set_verdicts([])
                self.report_liked_bars.set_data([])
                self.report_disliked_bars.set_data([])
            for row in self.rep_tree.get_children():
                self.rep_tree.delete(row)
            return

        idx = 0
        for i, r in enumerate(reports):
            if r["id"] == self.current_report_id:
                idx = i
                break
        self.rep_dropdown.current(idx)
        self._load_selected_report()

    def _load_selected_report(self):
        reports = self.db.get_reports()
        idx = self.rep_dropdown.current()
        if idx < 0 or idx >= len(reports):
            return

        t = self.theme
        r = reports[idx]
        self.current_report_id = r["id"]

        summary = self.db.get_report_summary(r["id"])
        entries = self.db.get_entries(r["id"])

        self.card_total.config(text=str(summary["total"]))
        self.card_pos.config(text=f"{summary['pos_pct']:.0f}%")
        self.card_mix.config(text=f"{summary['mix_pct']:.0f}%")
        self.card_neu.config(text=f"{summary['neu_pct']:.0f}%")
        self.card_neg.config(text=f"{summary['neg_pct']:.0f}%")

        self.report_split_bar.set_parts([
            (summary["neg_pct"], t["neg"]),
            (summary["neu_pct"], t["neutral"]),
            (summary["mix_pct"], t["mixed"]),
            (summary["pos_pct"], t["pos"]),
        ])
        self.leg_pos.config(text=f"● Positive {summary['pos_pct']:.0f}%")
        self.leg_mix.config(text=f"● Mixed {summary['mix_pct']:.0f}%")
        self.leg_neu.config(text=f"● Neutral {summary['neu_pct']:.0f}%")
        self.leg_neg.config(text=f"● Negative {summary['neg_pct']:.0f}%")
        self.report_speech_lbl.config(text=summary.get("overview_speech") or "—", fg=t["text"])
        self.report_pie.set_data([
            ("Negative", summary["neg_count"], t["neg"]),
            ("Neutral", summary["neu_count"], t["neutral"]),
            ("Mixed", summary["mix_count"], t["mixed"]),
            ("Positive", summary["pos_count"], t["pos"]),
        ])
        vcol = {"POSITIVE": t["pos"], "MIXED": t["mixed"], "NEUTRAL": t["neutral"],
                "NEGATIVE": t["neg"]}
        self.report_hist.set_verdicts([e["verdict"] for e in entries])
        self.report_dots.set_verdicts([e["verdict"] for e in entries],
                                      [vcol.get(e["verdict"], t["muted"]) for e in entries])

        # Top liked / disliked features in this report
        from collections import Counter
        like_counter = Counter()
        dislike_counter = Counter()
        for e in entries:
            for item in (e.get("liked") or "").split(","):
                item = item.strip()
                if item:
                    like_counter[item] += 1
            for item in (e.get("disliked") or "").split(","):
                item = item.strip()
                if item:
                    dislike_counter[item] += 1
        self._fill_top_list(self.top_likes_box, like_counter.most_common(3), t["pos"],
                            "No liked features yet.")
        self._fill_top_list(self.top_dislikes_box, dislike_counter.most_common(3), t["neg"],
                            "No disliked features yet.")
        if hasattr(self, "report_liked_bars"):
            self.report_liked_bars.set_data(like_counter.most_common(5), color=t["pos"])
            self.report_disliked_bars.set_data(dislike_counter.most_common(5), color=t["neg"])

        for row in self.rep_tree.get_children():
            self.rep_tree.delete(row)

        for no, e in enumerate(entries, 1):
            prev = e["text"]
            if len(prev) > 55:
                prev = prev[:52] + "..."
            self.rep_tree.insert("", "end", iid=str(e["id"]), values=(
                no,
                e["created_at"][:16],
                e["verdict"],
                f"{e['compound']:+.2f}",
                e["dominant_emotion"],
                e["theme"],
                prev,
            ))

    def _create_new_report_dialog(self):
        name = simpledialog.askstring("New Report", "Enter a name for the new report/collection:")
        if name and name.strip():
            try:
                new_id = self.db.create_report(name.strip())
                self.current_report_id = new_id
                self._refresh_reports_dropdown()
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def _delete_current_report(self):
        if not self.current_report_id:
            return
        if messagebox.askyesno("Confirm Delete", "Are you sure you want to delete this report and all its entries?"):
            self.db.delete_report(self.current_report_id)
            self.current_report_id = None
            self._refresh_reports_dropdown()

    def _export_current_report(self):
        if not self.current_report_id:
            messagebox.showinfo("Nothing to Export", "Select a report first.")
            return
        reports = self.db.get_reports()
        cur = next((r for r in reports if r["id"] == self.current_report_id), None)
        if not cur:
            messagebox.showinfo("Nothing to Export", "Select a report first.")
            return
        if not self.db.get_entries(self.current_report_id):
            messagebox.showinfo("Nothing to Export", "This report has no saved entries yet.")
            return
        default_name = self._safe_csv_name(cur["name"]) + ".csv"
        out_f = self._ask_save_csv_path("Export Report as CSV", default_name)
        if not out_f:
            return
        ok = self._write_csv_file(out_f, lambda p: self.db.export_report_csv(self.current_report_id, p))
        if ok:
            messagebox.showinfo("Export Successful", f"Saved to:\n{out_f}")

    def _on_report_tree_click(self, event):
        sel = self.rep_tree.selection()
        if not sel or not self.current_report_id:
            return
        entry_id = int(sel[0])
        entries = self.db.get_entries(self.current_report_id)
        match = next((e for e in entries if e["id"] == entry_id), None)
        if match:
            number = next((i + 1 for i, e in enumerate(entries) if e["id"] == entry_id), None)
            self._show_analysis_modal(
                title=f"Entry #{number if number is not None else match['id']} — Details",
                text=match.get("text", ""),
                meta_lines=[match.get("created_at", "")],
                fallback={"verdict": match.get("verdict"),
                          "compound": match.get("compound"),
                          "emotion": match.get("dominant_emotion"),
                          "theme": match.get("theme"),
                          "insight": match.get("insight_summary"),
                          "liked": [x.strip() for x in (match.get("liked") or "").split(",") if x.strip()],
                          "disliked": [x.strip() for x in (match.get("disliked") or "").split(",") if x.strip()],
                          "certainty": match.get("certainty", "")},
            )

    def _show_entry_modal(self, e, number=None):
        liked = [x.strip() for x in (e.get("liked") or "").split(",") if x.strip()]
        disliked = [x.strip() for x in (e.get("disliked") or "").split(",") if x.strip()]
        self._show_detail_modal(
            title=f"Entry #{number if number is not None else e['id']} — Details",
            text=e.get("text", ""),
            verdict=e.get("verdict", "NEUTRAL"),
            compound=e.get("compound", 0.0),
            emotion=e.get("dominant_emotion", "Neutral"),
            theme=e.get("theme", "General"),
            insight=e.get("insight_summary", ""),
            liked=liked, disliked=disliked, neutral=[],
            meta_lines=[e.get("created_at", "")],
            certainty=e.get("certainty", ""),
        )

    def _show_detail_modal(self, title, text, verdict, compound, emotion, theme, insight,
                           liked, disliked, neutral=None, meta_lines=None, certainty=""):
        """Floating window: full text, mood, why, liked and not-liked features."""
        t = self.theme
        top = tk.Toplevel(self.root)
        top.title(title)
        top.geometry("660x680")
        top.minsize(560, 540)
        top.configure(bg=t["card"])
        try:
            top.transient(self.root)
        except tk.TclError:
            pass

        pad = tk.Frame(top, bg=t["card"])
        pad.pack(fill="both", expand=True, padx=22, pady=18)

        color = self._verdict_color(verdict)
        head = tk.Frame(pad, bg=t["card"])
        head.pack(fill="x")
        if verdict == "UNSUPPORTED":
            tk.Label(head, text="🌐  LANGUAGE NOT SUPPORTED", font=_font(15, "bold"),
                     fg=color, bg=t["card"]).pack(side="left")
            tk.Label(head, text="—", font=_font(16, "bold"), fg=color, bg=t["card"]).pack(side="right")
        else:
            tk.Label(head, text=f"{self._verdict_emoji(verdict)}  {verdict}", font=_font(17, "bold"),
                     fg=color, bg=t["card"]).pack(side="left")
            try:
                score_txt = f"{float(compound):+.2f}"
            except (TypeError, ValueError):
                score_txt = "—"
            tk.Label(head, text=score_txt, font=_font(17, "bold"),
                     fg=color, bg=t["card"]).pack(side="right")

        if verdict == "UNSUPPORTED":
            sub_bits = ["English only"]
        else:
            sub_bits = [x for x in (emotion, theme) if x and x != "—"]
        tk.Label(pad, text="  ·  ".join(sub_bits), font=_font(8), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", pady=(2, 2))
        if verdict != "UNSUPPORTED" and certainty:
            tk.Label(pad, text=f"Certainty: {certainty}", font=_font(8), fg=t["muted"],
                     bg=t["card"]).pack(anchor="w", pady=(0, 2))
        meta_txt = "  ·  ".join(x for x in (meta_lines or []) if x)
        if meta_txt:
            tk.Label(pad, text=meta_txt, font=_font(8), fg=t["muted"], bg=t["card"],
                     wraplength=600, justify="left").pack(anchor="w", pady=(0, 10))
        else:
            tk.Frame(pad, bg=t["card"], height=8).pack()

        tk.Label(pad, text="FULL TEXT", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(anchor="w")
        text_wrap = tk.Frame(pad, bg=t["input"], highlightthickness=1,
                             highlightbackground=t["card_border"])
        text_wrap.pack(fill="x", pady=(4, 12))
        t_box = tk.Text(text_wrap, height=6, font=_font(10), bg=t["input"], fg=t["text"],
                        relief="flat", wrap="word", padx=10, pady=8, highlightthickness=0,
                        insertbackground=t["text"], selectbackground=t["accent"],
                        selectforeground=t["on_accent"])
        sb = ttk.Scrollbar(text_wrap, orient="vertical", command=t_box.yview,
                           style="TM.Vertical.TScrollbar")
        t_box.configure(yscrollcommand=sb.set)
        t_box.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=2)
        sb.pack(side="right", fill="y")
        t_box.insert("1.0", text or "")
        t_box.config(state="disabled")

        tk.Label(pad, text="VERDICT SPEECH", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(anchor="w")
        tk.Label(pad, text=insight or "—", font=_font(10), fg=t["text"], bg=t["card"],
                 wraplength=600, justify="left").pack(anchor="w", pady=(4, 12))

        blocks = [("LIKED FEATURES", liked, t["pos"]), ("NOT LIKED FEATURES", disliked, t["neg"])]
        if neutral:
            blocks.append(("NEUTRAL FEATURES", neutral, t["neutral"]))
        for label, items, col in blocks:
            tk.Label(pad, text=label, font=_font(8, "bold"), fg=col, bg=t["card"]).pack(
                anchor="w", pady=(4, 2))
            if items:
                self._flow_chips(pad, items, 580, dot_color=col)
            else:
                tk.Label(pad, text="—", font=_font(9), fg=t["muted"], bg=t["card"]).pack(
                    anchor="w", pady=(0, 6))

        PillButton(top, "Close", top.destroy, t, kind="ghost", padx=18, pady=8).pack(side="bottom", pady=10)

    def _show_analysis_modal(self, title, text, meta_lines=None, fallback=None):
        """Full window for one entry: the same result view as the Analyze page."""
        t = self.theme
        res = None
        if (text or "").strip():
            try:
                res = self.engine.analyze_text(text)
            except Exception:
                res = None
        fb = fallback or {}
        if not res:
            res = {
                "verdict_badge": fb.get("verdict") or "NEUTRAL",
                "overall_compound": fb.get("compound") or 0.0,
                "dominant_emotion": fb.get("emotion") or "Neutral",
                "theme": fb.get("theme") or "General Reflection",
                "insight_summary": fb.get("insight") or "—",
                "certainty": fb.get("certainty") or "",
                "likes": [{"aspect": x, "score": 0.6} for x in (fb.get("liked") or [])],
                "dislikes": [{"aspect": x, "score": 0.6} for x in (fb.get("disliked") or [])],
                "neutrals": [{"aspect": x, "score": 0.0} for x in (fb.get("neutral") or [])],
                "emotions": [],
                "language_ok": (fb.get("verdict") or "NEUTRAL") != "UNSUPPORTED",
            }

        verdict = res.get("verdict_badge") or "NEUTRAL"
        try:
            compound = float(res.get("overall_compound") or 0.0)
        except (TypeError, ValueError):
            compound = 0.0
        language_ok = res.get("language_ok", True)
        color = self._verdict_color(verdict)
        likes = [x for x in (res.get("likes") or []) if x.get("aspect")]
        neutrals = [x for x in (res.get("neutrals") or []) if x.get("aspect")]
        dislikes = [x for x in (res.get("dislikes") or []) if x.get("aspect")]

        top = tk.Toplevel(self.root)
        top.title(title)
        top.geometry("1000x820")
        top.minsize(760, 620)
        top.configure(bg=t["bg"])
        try:
            top.transient(self.root)
            top.bind("<Escape>", lambda e: top.destroy())
        except tk.TclError:
            pass

        btn_row = tk.Frame(top, bg=t["bg"])
        btn_row.pack(side="bottom", fill="x", pady=10)
        PillButton(btn_row, "Close", top.destroy, t, kind="ghost", padx=18, pady=8).pack()

        scroll = ScrollArea(top, t)
        scroll.pack(fill="both", expand=True)
        host = scroll.inner

        # 1. Verdict banner with the knob scale
        banner = Card(host, t, radius=16)
        banner.pack(fill="x", pady=(12, 12), padx=12)
        bb = banner.body
        brow = tk.Frame(bb, bg=t["card"])
        brow.pack(fill="x", padx=18, pady=(10, 0))
        if language_ok:
            head_txt = f"{self._verdict_emoji(verdict)}  {verdict}"
            head_font = _font(18, "bold")
            score_txt = f"{compound:+.2f}"
        else:
            head_txt = "🌐  LANGUAGE NOT SUPPORTED"
            head_font = _font(14, "bold")
            score_txt = "—"
        tk.Label(brow, text=head_txt, font=head_font, fg=color, bg=t["card"]).pack(side="left")
        right = tk.Frame(brow, bg=t["card"])
        right.pack(side="right")
        tk.Label(right, text=score_txt, font=_font(18, "bold"), fg=color, bg=t["card"]).pack(anchor="e")
        tk.Label(right, text="MOOD SCORE", font=_font(7, "bold"), fg=t["muted"], bg=t["card"]).pack(anchor="e")

        sub = tk.Frame(bb, bg=t["card"])
        sub.pack(fill="x", padx=18, pady=(6, 4))
        Chip(sub, res.get("theme") or "General", t, fg_key="accent_fg", bg_key="accent_soft",
             border_key=None, dot=t["accent"], size=8, bold=True, padx=10, pady=5).pack(side="left")
        if language_ok:
            bits = [x for x in (res.get("dominant_emotion"),) if x]
            if res.get("certainty"):
                bits.append(f"Certainty: {res['certainty']}")
            if bits:
                tk.Label(sub, text="  ·  ".join(bits), font=_font(8), fg=t["muted"],
                         bg=t["card"]).pack(side="left", padx=(12, 0))
        meta_txt = "  ·  ".join(x for x in (meta_lines or []) if x)
        if meta_txt:
            tk.Label(bb, text=meta_txt, font=_font(8), fg=t["muted"], bg=t["card"],
                     wraplength=900, justify="left").pack(anchor="w", padx=18, pady=(2, 0))
        scale = MoodScale(bb, t, compound if language_ok else 0.0,
                          color if language_ok else t["muted"])
        scale.pack(fill="x", padx=16, pady=(0, 4))

        # 2. Full text
        txt_card = Card(host, t, radius=16)
        txt_card.pack(fill="x", pady=(0, 12), padx=12)
        tb = txt_card.body
        tk.Label(tb, text="FULL TEXT", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(10, 4))
        text_box = tk.Text(tb, height=4, font=_font(10), bg=t["input"], fg=t["text"],
                           relief="flat", wrap="word", padx=10, pady=8, highlightthickness=1,
                           highlightbackground=t["card_border"], insertbackground=t["text"],
                           selectbackground=t["accent"], selectforeground=t["on_accent"])
        text_box.pack(fill="x", padx=18, pady=(0, 10))
        text_box.insert("1.0", text or "")
        text_box.config(state="disabled")

        # 3. Mood split bar and legend for this one entry
        split_card = Card(host, t, radius=16)
        split_card.pack(fill="x", pady=(0, 12), padx=12)
        sb = split_card.body
        tk.Label(sb, text="MOOD SPLIT", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 8))
        mood_tone = {"NEGATIVE": "neg", "NEUTRAL": "neutral", "MIXED": "mixed",
                     "POSITIVE": "pos"}
        pct = {k: (100 if (language_ok and verdict == k) else 0) for k in mood_tone}
        split_bar = SplitBar(sb, t, [])
        split_bar.pack(fill="x", padx=18)
        split_bar.set_parts([(pct[k], t[c]) for k, c in mood_tone.items() if pct[k] > 0])
        legend = tk.Frame(sb, bg=t["card"])
        legend.pack(fill="x", padx=18, pady=(10, 12))
        for name, key in (("Negative", "neg"), ("Neutral", "neutral"),
                          ("Mixed", "mixed"), ("Positive", "pos")):
            tk.Label(legend, text=f"● {name} {pct[name.upper()]}%", font=_font(7, "bold"),
                     fg=t[key], bg=t["card"]).pack(side="left", padx=(0, 10))

        # 4. Verdict speech
        sp_card = Card(host, t, radius=16)
        sp_card.pack(fill="x", pady=(0, 12), padx=12)
        spb = sp_card.body
        tk.Label(spb, text="VERDICT SPEECH", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 4))
        speech = tk.Label(spb, text=res.get("insight_summary") or "—", font=_font(10),
                          fg=t["text"], bg=t["card"], justify="left", wraplength=900)
        speech.pack(anchor="w", fill="x", padx=18, pady=(0, 12))
        spb.bind("<Configure>", lambda e: speech.config(wraplength=max(300, e.width - 36)))

        # 5. Why this verdict and emotion spectrum
        two = tk.Frame(host, bg=t["bg"])
        two.pack(fill="x", pady=(0, 12), padx=12)
        two.columnconfigure(0, weight=1, uniform="why")
        two.columnconfigure(1, weight=1, uniform="why")

        why_card = Card(two, t, radius=16)
        why_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        wb = why_card.body
        tk.Label(wb, text="WHY THIS VERDICT", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 6))
        why_box = tk.Frame(wb, bg=t["card"])
        why_box.pack(fill="x", padx=18, pady=(0, 12))
        groups = [("Liked", [x["aspect"] for x in likes], t["pos"]),
                  ("Neutral", [x["aspect"] for x in neutrals], t["neutral"]),
                  ("Not liked", [x["aspect"] for x in dislikes], t["neg"])]
        for gname, names, gcol in groups:
            if not names:
                continue
            tk.Label(why_box, text=gname, font=_font(8, "bold"), fg=gcol,
                     bg=t["card"]).pack(anchor="w", pady=(4, 2))
            self._flow_chips(why_box, names[:8], 380, dot_color=gcol)
        if not any(names for _g, names, _c in groups):
            self._placeholder(why_box, "—")

        emo_card = Card(two, t, radius=16)
        emo_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        eb = emo_card.body
        tk.Label(eb, text="EMOTION SPECTRUM", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 6))
        emo_box = tk.Frame(eb, bg=t["card"])
        emo_box.pack(fill="x", padx=18, pady=(0, 12))
        emotions = res.get("emotions") or []
        if emotions:
            for emo_name, val in emotions:
                erow = tk.Frame(emo_box, bg=t["card"])
                erow.pack(fill="x", pady=3)
                ecol = self._emotion_color(emo_name)
                tk.Label(erow, text=emo_name, font=_font(9), fg=t["text"], bg=t["card"],
                         width=10, anchor="w").pack(side="left")
                try:
                    pct_txt = f"{int(round(float(val)))}%"
                except (TypeError, ValueError):
                    pct_txt = f"{val}%"
                tk.Label(erow, text=pct_txt, font=_font(9, "bold"),
                         fg=ecol, bg=t["card"], width=4, anchor="e").pack(side="right")
                ModernBar(erow, t, val, ecol, height=10).pack(side="left", fill="x",
                                                                  expand=True)
        else:
            tk.Label(emo_box, text="No clear emotion found in this text.", font=_font(9),
                     fg=t["muted"], bg=t["card"]).pack(anchor="w")

        # 6. Charts: mood share, histogram, feature mood
        def _card(parent, col, chart_title, color_key="muted", padx=(0, 0)):
            card = Card(parent, t, radius=16)
            card.grid(row=0, column=col, sticky="nsew", padx=padx)
            body_c = card.body
            tk.Label(body_c, text=chart_title, font=_font(8, "bold"), fg=t[color_key],
                     bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
            return body_c

        ch_row = tk.Frame(host, bg=t["bg"])
        ch_row.pack(fill="x", pady=(0, 12), padx=12)
        for c in range(3):
            ch_row.columnconfigure(c, weight=1, uniform="dchart")
        pcol = _card(ch_row, 0, "MOOD SHARE", padx=(0, 6))
        pie = PieChart(pcol, t, height=150, total_word="features")
        pie.pack(fill="x", padx=6, pady=(0, 8))
        pie.set_data([("Disliked", len(dislikes), t["neg"]),
                      ("Neutral", len(neutrals), t["neutral"]),
                      ("Liked", len(likes), t["pos"])])

        hcol = _card(ch_row, 1, "MOOD HISTOGRAM", padx=(6, 6))
        hist = HistogramChart(hcol, t, height=150)
        hist.pack(fill="x", padx=6, pady=(0, 8))
        hist.set_verdicts([verdict] if language_ok else [])

        dcol = _card(ch_row, 2, "FEATURE MOOD", padx=(6, 0))
        feature_dots = FeatureDotChart(dcol, t, height=150)
        feature_dots.pack(fill="x", padx=6, pady=(0, 8))
        pts = []
        for item in likes:
            pts.append((item.get("aspect", ""), abs(float(item.get("score", 0.6) or 0.6)) or 0.35))
        for item in dislikes:
            pts.append((item.get("aspect", ""), -abs(float(item.get("score", 0.6) or 0.6)) or -0.35))
        for item in neutrals:
            pts.append((item.get("aspect", ""), 0.0))
        feature_dots.set_data(pts)

        # 7. Liked and disliked feature bars
        bar_row = tk.Frame(host, bg=t["bg"])
        bar_row.pack(fill="x", pady=(0, 12), padx=12)
        bar_row.columnconfigure(0, weight=1, uniform="dbar")
        bar_row.columnconfigure(1, weight=1, uniform="dbar")
        lbars = _card(bar_row, 0, "LIKED FEATURES", "pos", padx=(0, 6))
        liked_bars = HBarChart(lbars, t, height=120, color=t["pos"])
        liked_bars.pack(fill="x", padx=6, pady=(0, 8))
        liked_bars.set_data([(x["aspect"], 1) for x in likes], color=t["pos"])
        dbars = _card(bar_row, 1, "DISLIKED FEATURES", "neg", padx=(6, 0))
        disliked_bars = HBarChart(dbars, t, height=120, color=t["neg"])
        disliked_bars.pack(fill="x", padx=6, pady=(0, 8))
        disliked_bars.set_data([(x["aspect"], 1) for x in dislikes], color=t["neg"])

        # 8. Feature feedback
        feat_card = Card(host, t, radius=16)
        feat_card.pack(fill="x", pady=(0, 12), padx=12)
        fbb = feat_card.body
        tk.Label(fbb, text="FEATURE FEEDBACK", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(10, 6))
        feat_box = tk.Frame(fbb, bg=t["card"])
        feat_box.pack(fill="x", padx=18, pady=(0, 12))
        for c in range(3):
            feat_box.columnconfigure(c, weight=1, uniform="dfeat")
        feature_groups = [("Liked", [x["aspect"] for x in likes], t["pos"]),
                          ("Neutral", [x["aspect"] for x in neutrals], t["neutral"]),
                          ("Not liked", [x["aspect"] for x in dislikes], t["neg"])]
        for col, (gname, names, gcol) in enumerate(feature_groups):
            colf = tk.Frame(feat_box, bg=t["card"])
            colf.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 18, 0))
            tk.Label(colf, text=gname, font=_font(9, "bold"), fg=gcol,
                     bg=t["card"]).pack(anchor="w", pady=(0, 6))
            if names:
                self._flow_chips(colf, names, 260, dot_color=gcol)
            else:
                tk.Label(colf, text="—", font=_font(9), fg=t["muted"],
                         bg=t["card"]).pack(anchor="w")

        if hasattr(scroll, "refresh"):
            scroll.refresh()
            scroll.canvas.yview_moveto(0.0)

    # ----------------------------------------------------------
    # VIEW 3: BATCH FILE IMPORT
    # ----------------------------------------------------------
    def _build_batch_view(self):
        t = self.theme

        self.batch_scroll = ScrollArea(self.view_batch, t)
        self.batch_scroll.pack(fill="both", expand=True)
        host = self.batch_scroll.inner
        self._page_header(host, "Batch Import",
                          "Analyze many texts at once from a CSV or TXT file, or type sentences line by line. "
                          "See the mood split and export the results.")

        # Upload card
        u_card = Card(host, t, radius=16)
        u_card.pack(fill="x", pady=(0, 12))
        u_row = tk.Frame(u_card.body, bg=t["card"])
        u_row.pack(fill="x", padx=18, pady=14)

        PillButton(u_row, "📂  Choose File (CSV / TXT)", self._browse_batch_file, t, kind="primary",
                   padx=16, pady=8, size=9).pack(side="left", padx=(0, 12))

        if self.selected_batch_file:
            fname = f"Selected: {os.path.basename(self.selected_batch_file)}"
            ffg = t["text"]
        else:
            fname = "Select a CSV or TXT file to process multiple entries at once."
            ffg = t["muted"]
        self.batch_file_lbl = tk.Label(u_row, text=fname, font=_font(9), fg=ffg, bg=t["card"])
        self.batch_file_lbl.pack(side="left", fill="x", expand=True)

        self.batch_run_btn = PillButton(u_row, "⚡  Run Batch Analysis", self._run_batch_analysis, t,
                                        kind="success", padx=14, pady=8, size=9)
        self.batch_run_btn.pack(side="right")
        self.batch_run_btn.set_enabled(bool(self.selected_batch_file))

        # Typed input card (one sentence per line)
        ty_card = Card(host, t, radius=16)
        ty_card.pack(fill="x", pady=(0, 12))
        tyb = ty_card.body
        ty_hdr = tk.Frame(tyb, bg=t["card"])
        ty_hdr.pack(fill="x", padx=18, pady=(10, 6))
        tk.Label(ty_hdr, text="OR TYPE SENTENCES  ·  ONE PER LINE", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(side="left")
        tk.Label(ty_hdr, text="Enter to analyze  ·  Shift + Enter for a new line", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(side="right")
        self.batch_input = tk.Text(
            tyb, height=3, font=_font(11), bg=t["input"], fg=t["text"],
            insertbackground=t["text"], selectbackground=t["accent"],
            selectforeground=t["on_accent"], relief="flat", wrap="word", padx=14, pady=8,
            highlightthickness=1, highlightbackground=t["card_border"],
            highlightcolor=t["accent"],
        )
        self.batch_input.pack(fill="x", padx=18, pady=(0, 8))
        self.batch_input.bind("<Return>", lambda e: (self._analyze_batch_text(), "break")[1])
        self.batch_input.bind("<Shift-Return>", self._batch_newline)
        ty_btns = tk.Frame(tyb, bg=t["card"])
        ty_btns.pack(fill="x", padx=18, pady=(0, 12))
        PillButton(ty_btns, "⚡  Analyze Typed Text", self._analyze_batch_text, t, kind="primary",
                   padx=18, pady=7, size=9).pack(side="left", padx=(0, 8))
        PillButton(ty_btns, "Clear", self._clear_batch_text, t, kind="plain",
                   padx=12, pady=7, size=9, bold=False).pack(side="left")

        # Batch mood overview card
        sum_card = Card(host, t, radius=16)
        sum_card.pack(fill="x", pady=(0, 12))
        sb_body = sum_card.body
        s_hdr = tk.Frame(sb_body, bg=t["card"])
        s_hdr.pack(fill="x", padx=18, pady=(12, 8))
        tk.Label(s_hdr, text="BATCH MOOD OVERVIEW", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(side="left")
        self.batch_split_bar = SplitBar(sb_body, t, [])
        self.batch_split_bar.pack(fill="x", padx=18)
        self.batch_legend = tk.Frame(sb_body, bg=t["card"])
        self.batch_legend.pack(fill="x", padx=18, pady=(8, 12))

        # Batch verdict speech card
        sp_card = Card(host, t, radius=16)
        sp_card.pack(fill="x", pady=(0, 12))
        spb = sp_card.body
        tk.Label(spb, text="BATCH VERDICT SPEECH", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 4))
        self.batch_speech_lbl = tk.Label(spb, text="", font=_font(10), fg=t["text"],
                                         bg=t["card"], justify="left", wraplength=900)
        self.batch_speech_lbl.pack(anchor="w", fill="x", padx=18, pady=(0, 12))
        spb.bind("<Configure>",
                 lambda e: self.batch_speech_lbl.config(wraplength=max(300, e.width - 36)))

        # Batch improvement card
        im_card = Card(host, t, radius=16)
        im_card.pack(fill="x", pady=(0, 12))
        imb = im_card.body
        tk.Label(imb, text="WHAT CAN BE IMPROVED", font=_font(8, "bold"), fg=t["muted"],
                 bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 4))
        self.batch_improve_lbl = tk.Label(imb, text="", font=_font(9), fg=t["text"],
                                          bg=t["card"], justify="left", wraplength=900)
        self.batch_improve_lbl.pack(anchor="w", fill="x", padx=18, pady=(0, 12))
        imb.bind("<Configure>",
                 lambda e: self.batch_improve_lbl.config(wraplength=max(300, e.width - 36)))
        self._render_batch_summary()

        # Charts: each chart in its own card
        def _bchart_card(parent, col, title, color_key="muted", padx=(0, 0)):
            card = Card(parent, t, radius=16)
            card.grid(row=0, column=col, sticky="nsew", padx=padx)
            body_c = card.body
            tk.Label(body_c, text=title, font=_font(8, "bold"), fg=t[color_key],
                     bg=t["card"]).pack(anchor="w", padx=14, pady=(12, 4))
            return body_c

        ch_row = tk.Frame(host, bg=t["bg"])
        ch_row.pack(fill="x", pady=(0, 12))
        for c in range(3):
            ch_row.columnconfigure(c, weight=1, uniform="bch")
        bc1 = _bchart_card(ch_row, 0, "MOOD SHARE", padx=(0, 6))
        self.batch_pie = PieChart(bc1, t, height=160, total_word="reviews")
        self.batch_pie.pack(fill="x", padx=6, pady=(0, 8))
        bc2 = _bchart_card(ch_row, 1, "MOOD HISTOGRAM", padx=(6, 6))
        self.batch_hist = HistogramChart(bc2, t, height=160)
        self.batch_hist.pack(fill="x", padx=6, pady=(0, 8))
        bc3 = _bchart_card(ch_row, 2, "REVIEW DOT CHART", padx=(6, 0))
        self.batch_dots = DotPlot(bc3, t, height=160)
        self.batch_dots.pack(fill="x", padx=6, pady=(0, 8))

        bar_row = tk.Frame(host, bg=t["bg"])
        bar_row.pack(fill="x", pady=(0, 12))
        bar_row.columnconfigure(0, weight=1, uniform="bbar")
        bar_row.columnconfigure(1, weight=1, uniform="bbar")
        bb1 = _bchart_card(bar_row, 0, "LIKED FEATURES", "pos", padx=(0, 6))
        self.batch_liked_bars = HBarChart(bb1, t, height=140, color=t["pos"])
        self.batch_liked_bars.pack(fill="x", padx=6, pady=(0, 8))
        bb2 = _bchart_card(bar_row, 1, "DISLIKED FEATURES", "neg", padx=(6, 0))
        self.batch_disliked_bars = HBarChart(bb2, t, height=140, color=t["neg"])
        self.batch_disliked_bars.pack(fill="x", padx=6, pady=(0, 8))

        # Table
        tbl_card = Card(host, t, radius=16)
        tbl_card.pack(fill="both", expand=True)
        tb = tbl_card.body

        t_hdr = tk.Frame(tb, bg=t["card"])
        t_hdr.pack(fill="x", padx=18, pady=(14, 8))
        tk.Label(t_hdr, text="BATCH ANALYZED ENTRIES", font=_font(8, "bold"), fg=t["muted"], bg=t["card"]).pack(side="left")
        tk.Label(t_hdr, text="Double-click a row to see the full text", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(side="left", padx=(12, 0))

        self.batch_export_btn = PillButton(t_hdr, "⬇  Export Analyzed CSV", self._export_batch_file, t,
                                           kind="ghost", padx=12, pady=6, size=8)
        self.batch_export_btn.pack(side="right")
        self.batch_export_btn.set_enabled(bool(self.batch_results))
        self.batch_save_btn = PillButton(t_hdr, "💾  Save to Report", self._save_batch_to_report, t,
                                         kind="ghost", padx=12, pady=6, size=8)
        self.batch_save_btn.pack(side="right", padx=(0, 8))
        self.batch_save_btn.set_enabled(bool(self.batch_results))

        tree_f = tk.Frame(tb, bg=t["card"])
        tree_f.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        self.batch_tree = ttk.Treeview(
            tree_f, style="TM.Treeview", height=7,
            columns=("id", "verdict", "score", "preview", "likes", "dislikes"), show="headings")
        self.batch_tree.heading("id", text="#")
        self.batch_tree.heading("verdict", text="Verdict")
        self.batch_tree.heading("score", text="Score")
        self.batch_tree.heading("preview", text="Text Content")
        self.batch_tree.heading("likes", text="Positive Drivers")
        self.batch_tree.heading("dislikes", text="Friction Drivers")

        self.batch_tree.column("id", width=32, anchor="center", stretch=False)
        self.batch_tree.column("verdict", width=98, anchor="center", stretch=False)
        self.batch_tree.column("score", width=55, anchor="center", stretch=False)
        self.batch_tree.column("preview", width=235, anchor="w")
        self.batch_tree.column("likes", width=140, anchor="w")
        self.batch_tree.column("dislikes", width=155, anchor="w")

        sb = ttk.Scrollbar(tree_f, orient="vertical", command=self.batch_tree.yview,
                           style="TM.Vertical.TScrollbar")
        self.batch_tree.configure(yscrollcommand=sb.set)
        self.batch_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.batch_tree.bind("<Double-1>", self._on_batch_tree_click)

        if self.batch_results:
            self._populate_batch_tree()

    def _render_batch_summary(self):
        t = self.theme
        for w in self.batch_legend.winfo_children():
            w.destroy()
        results = self.batch_results or []
        n = len(results)
        if n == 0:
            self.batch_split_bar.set_parts([])
            tk.Label(self.batch_legend, text="Choose a file and run the analysis to see the mood split.",
                     font=_font(9), fg=t["muted"], bg=t["card"]).pack(side="left")
            try:
                self.batch_speech_lbl.config(
                    text="Run Batch Analysis to see the full verdict speech for all reviews.", fg=t["muted"])
                self.batch_improve_lbl.config(text="—", fg=t["muted"])
                self.batch_pie.set_data([])
                self.batch_hist.set_scores([])
                self.batch_dots.set_points([])
                self.batch_liked_bars.set_data([])
                self.batch_disliked_bars.set_data([])
            except (tk.TclError, AttributeError):
                pass
            return

        pos = sum(1 for r in results if r.get("verdict_badge") == "POSITIVE")
        mix = sum(1 for r in results if r.get("verdict_badge") == "MIXED")
        neu = sum(1 for r in results if r.get("verdict_badge") == "NEUTRAL")
        neg = sum(1 for r in results if r.get("verdict_badge") == "NEGATIVE")
        uns = sum(1 for r in results if r.get("verdict_badge") == "UNSUPPORTED")
        parts = [(neg, t["neg"]), (neu, t["neutral"]), (mix, t["mixed"]), (pos, t["pos"])]
        if uns:
            parts.append((uns, t["muted"]))
        self.batch_split_bar.set_parts(parts)

        stats = [
            (f"Entries  {n}", t["text"]),
            (f"● Negative  {neg}", t["neg"]),
            (f"● Neutral  {neu}", t["neutral"]),
            (f"● Mixed  {mix}", t["mixed"]),
            (f"● Positive  {pos}", t["pos"]),
        ]
        if uns:
            stats.append((f"● Not English  {uns}", t["muted"]))
        for text, color in stats:
            tk.Label(self.batch_legend, text=text, font=_font(9, "bold"), fg=color,
                     bg=t["card"]).pack(side="left", padx=(0, 20))
        try:
            summary = self.batch_processor._aggregate_results(results)
            self.batch_speech_lbl.config(
                text=summary.get("overview_speech") or "—", fg=t["text"])
            self.batch_improve_lbl.config(
                text=summary.get("improvement_summary") or "—", fg=t["text"])
            self.batch_pie.set_data([
                ("Negative", neg, t["neg"]), ("Neutral", neu, t["neutral"]),
                ("Mixed", mix, t["mixed"]), ("Positive", pos, t["pos"]),
            ] + ([("Not English", uns, t["muted"])] if uns else []))
            verdicts = [r.get("verdict_badge", "NEUTRAL") for r in results]
            self.batch_hist.set_verdicts(verdicts)
            vcol = {"POSITIVE": t["pos"], "MIXED": t["mixed"], "NEUTRAL": t["neutral"],
                    "NEGATIVE": t["neg"], "UNSUPPORTED": t["muted"]}
            self.batch_dots.set_verdicts(
                verdicts, [vcol.get(v, t["muted"]) for v in verdicts])
            self.batch_liked_bars.set_data(summary.get("top_likes", []), color=t["pos"])
            self.batch_disliked_bars.set_data(summary.get("top_dislikes", []), color=t["neg"])
        except Exception:
            pass

    def _populate_batch_tree(self):
        for row in self.batch_tree.get_children():
            self.batch_tree.delete(row)
        results = self.batch_results or []
        for idx, r in enumerate(results):
            likes_str = ", ".join(_short(x["aspect"], 22) for x in r.get("likes", [])) or "—"
            dislikes_str = ", ".join(_short(x["aspect"], 22) for x in r.get("dislikes", [])) or "—"
            prev = r.get("original_text", "")
            if len(prev) > 46:
                prev = prev[:43].rstrip() + "..."
            self.batch_tree.insert("", "end", iid=str(idx), values=(
                idx + 1,
                r.get("verdict_badge", "NEUTRAL"),
                f"{r.get('overall_compound', 0.0):+.2f}",
                prev,
                likes_str,
                dislikes_str,
            ))

    def _row_meta_text(self, row):
        """Small meta line from the original CSV row (author, rating, date...)."""
        if not isinstance(row, dict):
            return ""
        wanted = ("author", "name", "user", "username", "reviewer", "customer",
                  "rating", "stars", "date", "time", "likes")
        lowered = {str(k).lower().strip(): k for k in row.keys()}
        parts = []
        for w in wanted:
            if w not in lowered:
                continue
            val = row.get(lowered[w])
            if val is None:
                continue
            val = str(val).strip()
            if not val or len(val) > 40:
                continue
            if w in ("rating", "stars"):
                try:
                    if float(val) <= 5:
                        val = f"{val}★"
                except ValueError:
                    pass
            parts.append(f"{w.capitalize()}: {val}")
            if len(parts) >= 4:
                break
        return "  ·  ".join(parts)

    def _on_batch_tree_click(self, event):
        row_id = self.batch_tree.identify_row(event.y)
        if not row_id:
            return
        try:
            idx = int(row_id)
        except ValueError:
            return
        results = self.batch_results or []
        if idx < 0 or idx >= len(results):
            return
        r = results[idx]
        meta = self._row_meta_text(r.get("original_row"))
        self._show_analysis_modal(
            title=f"Review #{r.get('row_id', idx + 1)} — Details",
            text=r.get("original_text", ""),
            meta_lines=[meta] if meta else None,
            fallback={"verdict": r.get("verdict_badge"),
                      "compound": r.get("overall_compound"),
                      "emotion": r.get("dominant_emotion"),
                      "theme": r.get("theme"),
                      "insight": r.get("insight_summary"),
                      "liked": [x["aspect"] for x in r.get("likes", []) if x.get("aspect")],
                      "disliked": [x["aspect"] for x in r.get("dislikes", []) if x.get("aspect")],
                      "neutral": [x["aspect"] for x in r.get("neutrals", []) if x.get("aspect")],
                      "certainty": r.get("certainty", "")},
        )

    def _browse_batch_file(self):
        f = filedialog.askopenfilename(title="Select File",
                                       filetypes=[("Data Files", "*.csv *.txt"), ("All Files", "*.*")])
        if f:
            self.selected_batch_file = f
            self.batch_file_lbl.config(text=f"Selected: {os.path.basename(f)}", fg=self.theme["text"])
            self.batch_run_btn.set_enabled(True)

    def _batch_newline(self, event=None):
        self.batch_input.insert("insert", "\n")
        self.batch_input.see("insert")
        return "break"

    def _clear_batch_text(self):
        self.batch_input.delete("1.0", tk.END)

    def _analyze_batch_text(self):
        """Analyze the typed sentences (one per line) like a batch file."""
        raw = self.batch_input.get("1.0", tk.END)
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if not lines:
            messagebox.showinfo("Nothing to Analyze",
                                "Type at least one sentence first. Put one sentence on each line.")
            return
        results = []
        try:
            for line in lines:
                res = self.diagnostics.analyze_review(line)
                if not res:
                    continue
                res["row_id"] = len(results) + 1
                res["original_text"] = line
                res["original_row"] = {"Review": line}
                results.append(res)
        except Exception:
            err = traceback.format_exc()
            messagebox.showerror("Error", f"Failed to analyze the typed text:\n{err}")
            return
        # Typed sentences replace the old batch results.
        self.selected_batch_file = None
        self.batch_default_name = "typed_reviews"
        try:
            self.batch_file_lbl.config(text="Analyzed typed sentences (one per line).",
                                       fg=self.theme["text"])
            self.batch_run_btn.set_enabled(False)
        except (tk.TclError, AttributeError):
            pass
        self.batch_results = results
        self._populate_batch_tree()
        self._render_batch_summary()
        self.batch_export_btn.set_enabled(bool(results))
        self.batch_save_btn.set_enabled(bool(results))
        messagebox.showinfo("Success", f"Processed {len(results)} lines successfully!")

    def _run_batch_analysis(self, silent=False):
        if not self.selected_batch_file:
            return
        try:
            summary, results, cols, text_col = self.batch_processor.process_file(self.selected_batch_file)
            self.batch_default_name = os.path.splitext(os.path.basename(self.selected_batch_file))[0]
            self.batch_results = results
            self._populate_batch_tree()
            self._render_batch_summary()
            self.batch_export_btn.set_enabled(True)
            self.batch_save_btn.set_enabled(True)
            if not silent:
                messagebox.showinfo("Success", f"Processed {len(results)} rows successfully!")
        except Exception:
            err = traceback.format_exc()
            messagebox.showerror("Error", f"Failed to process file:\n{err}")

    def _save_batch_to_report(self):
        results = self.batch_results or []
        if not results:
            messagebox.showinfo("Nothing to Save", "Run Batch Analysis first.")
            return
        target_id, rep_name = self._ask_report_target(
            f"Save these {len(results)} batch entries into which report?")
        if not target_id:
            return
        saved = 0
        try:
            for r in results:
                text = r.get("original_text", "")
                if not text:
                    continue
                entry = {
                    "text": text,
                    "verdict_badge": r.get("verdict_badge", "NEUTRAL"),
                    "overall_compound": r.get("overall_compound", 0.0),
                    "dominant_emotion": r.get("dominant_emotion", "Neutral"),
                    "theme": r.get("theme", "General Reflection"),
                    "insight_summary": r.get("insight_summary", ""),
                    "certainty": r.get("certainty", ""),
                    "liked": ", ".join(x.get("aspect", "") for x in r.get("likes", []) if x.get("aspect")),
                    "disliked": ", ".join(x.get("aspect", "") for x in r.get("dislikes", []) if x.get("aspect")),
                }
                self.db.add_entry(target_id, entry)
                saved += 1
        except Exception as e:
            messagebox.showerror("Save Failed", f"Saved {saved} entries, then an error occurred:\n{e}")
            return
        messagebox.showinfo("Saved", f"Saved {saved} entries to report '{rep_name}'!")

    def _export_batch_file(self):
        if not self.batch_results:
            messagebox.showinfo("Nothing to Export", "Run Batch Analysis first.")
            return
        if self.selected_batch_file:
            base = os.path.splitext(os.path.basename(self.selected_batch_file))[0]
        elif self.batch_default_name:
            base = self.batch_default_name
        else:
            base = "batch"
        default_name = self._safe_csv_name(base) + "_analyzed.csv"
        out_f = self._ask_save_csv_path("Export Analyzed CSV", default_name)
        if not out_f:
            return
        ok = self._write_csv_file(out_f, lambda p: self.batch_processor.export_csv(self.batch_results, p))
        if ok:
            messagebox.showinfo("Export Successful", f"Saved to:\n{out_f}")


    # ----------------------------------------------------------
    # VIEW 4: LINK TO CSV
    # ----------------------------------------------------------
    def _build_link_view(self):
        t = self.theme

        self._page_header(self.view_link, "Link to CSV",
                          "Paste a YouTube or Daraz link to get comments. Or import a file you saved from "
                          "Amazon, Facebook, Instagram, TikTok and other sites.")

        # 1. Link card
        l_card = Card(self.view_link, t, radius=16)
        l_card.pack(fill="x", pady=(0, 12))
        lb = l_card.body

        tk.Label(lb, text="PAGE LINK", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(anchor="w", padx=18, pady=(12, 6))

        row = tk.Frame(lb, bg=t["card"])
        row.pack(fill="x", padx=18)

        self.link_var = tk.StringVar(value=self.link_url)
        link_box = tk.Frame(row, bg=t["input"], highlightthickness=1,
                            highlightbackground=t["card_border"], highlightcolor=t["accent"])
        link_box.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.link_entry = tk.Entry(
            link_box, textvariable=self.link_var, font=_font(10),
            bg=t["input"], fg=t["text"], insertbackground=t["text"],
            selectbackground=t["accent"], selectforeground=t["on_accent"],
            relief="flat", highlightthickness=0,
        )
        self.link_entry.pack(side="left", fill="x", expand=True, padx=12, pady=9)
        self.link_entry.bind("<Return>", lambda e: self._get_link_comments())

        self.link_get_btn = PillButton(row, "⬇  Get Comments", self._get_link_comments, t,
                                       kind="primary", padx=16, pady=9, size=9)
        self.link_get_btn.pack(side="left")

        p_row = tk.Frame(lb, bg=t["card"])
        p_row.pack(fill="x", padx=18, pady=(10, 0))

        lim_box = tk.Frame(p_row, bg=t["card"])
        lim_box.pack(side="right")
        tk.Label(lim_box, text="Max comments", font=_font(8), fg=t["muted"],
                 bg=t["card"]).pack(side="left", padx=(0, 6))
        self.link_limit_var = tk.StringVar(value=self.link_limit)
        lim_cb = ttk.Combobox(lim_box, textvariable=self.link_limit_var, width=6, state="readonly",
                              values=["100", "200", "500", "1000", "All"],
                              style="TM.TCombobox", font=_font(9))
        lim_cb.pack(side="left")
        lim_cb.bind("<<ComboboxSelected>>", lambda e: setattr(self, "link_limit", self.link_limit_var.get()))

        self.link_platform_box = tk.Frame(p_row, bg=t["card"])
        self.link_platform_box.pack(side="left")
        self.link_platform_hint = tk.Label(p_row, text="", font=_font(8), fg=t["muted"], bg=t["card"])
        self.link_platform_hint.pack(side="left", padx=(10, 0))


        self.link_status_lbl = tk.Label(lb, text="Paste a page link above, then click Get Comments.",
                                        font=_font(9), fg=t["muted"], bg=t["card"], justify="left", anchor="w")
        self.link_status_lbl.pack(fill="x", padx=18, pady=(8, 10))
        self.link_status_lbl.bind("<Configure>",
                                  lambda e: self.link_status_lbl.config(wraplength=max(300, e.width - 4)))

        # Import from a file or from pasted text (Amazon, Facebook, Instagram, TikTok, any site)
        imp_row = tk.Frame(lb, bg=t["card"])
        imp_row.pack(fill="x", padx=18, pady=(0, 12))
        tk.Label(imp_row, text="No link? Import comments you saved or copied from any site:",
                 font=_font(8), fg=t["muted"], bg=t["card"]).pack(side="left")
        PillButton(imp_row, "📋  Paste Text", self._paste_link_comments, t, kind="ghost",
                   padx=10, pady=5, size=8).pack(side="right")
        PillButton(imp_row, "📂  Import File (CSV / JSON / TXT)", self._import_link_file, t, kind="ghost",
                   padx=10, pady=5, size=8).pack(side="right", padx=(0, 8))

        self.link_var.trace_add("write", self._on_link_change)
        self._on_link_change()
        if self.link_busy:
            self.link_get_btn.set_text("⏳  Downloading…")

        # 2. Results card
        r_card = Card(self.view_link, t, radius=16)
        r_card.pack(fill="both", expand=True)
        rb = r_card.body

        r_hdr = tk.Frame(rb, bg=t["card"])
        r_hdr.pack(fill="x", padx=18, pady=(14, 8))
        self.link_count_lbl = tk.Label(r_hdr, text="COMMENTS FOUND  ·  0", font=_font(8, "bold"),
                                       fg=t["muted"], bg=t["card"])
        self.link_count_lbl.pack(side="left")
        tk.Label(r_hdr, text="Double-click a row to see the full comment and mood", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(side="left", padx=(12, 0))

        self.link_save_btn = PillButton(r_hdr, "⬇  Save CSV", self._save_link_csv, t,
                                        kind="ghost", padx=12, pady=6, size=8)
        self.link_save_btn.pack(side="right")
        self.link_save_btn.set_enabled(False)
        self.link_batch_btn = PillButton(r_hdr, "▦  Open in Batch Import", self._open_link_in_batch, t,
                                         kind="ghost", padx=12, pady=6, size=8)
        self.link_batch_btn.pack(side="right", padx=(0, 8))
        self.link_batch_btn.set_enabled(False)

        tree_f = tk.Frame(rb, bg=t["card"])
        tree_f.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        self.link_tree = ttk.Treeview(
            tree_f, style="TM.Treeview", height=7,
            columns=("id", "author", "rating", "comment", "likes", "date"), show="headings")
        self.link_tree.heading("id", text="#")
        self.link_tree.heading("author", text="Author")
        self.link_tree.heading("rating", text="Rating")
        self.link_tree.heading("comment", text="Comment")
        self.link_tree.heading("likes", text="Likes")
        self.link_tree.heading("date", text="Date")

        self.link_tree.column("id", width=36, anchor="center", stretch=False)
        self.link_tree.column("author", width=140, anchor="w", stretch=False)
        self.link_tree.column("rating", width=55, anchor="center", stretch=False)
        self.link_tree.column("comment", width=330, anchor="w")
        self.link_tree.column("likes", width=60, anchor="center", stretch=False)
        self.link_tree.column("date", width=120, anchor="w", stretch=False)

        sb = ttk.Scrollbar(tree_f, orient="vertical", command=self.link_tree.yview,
                           style="TM.Vertical.TScrollbar")
        self.link_tree.configure(yscrollcommand=sb.set)
        self.link_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.link_tree.bind("<Double-1>", self._on_link_tree_click)

        self._populate_link_tree()

    def _on_link_tree_click(self, event):
        row_id = self.link_tree.identify_row(event.y)
        if not row_id:
            return
        try:
            idx = int(row_id)
        except ValueError:
            return
        if idx < 0 or idx >= len(self.link_comments):
            return
        c = self.link_comments[idx]
        text = c.get("comment", "") or ""
        res = self.engine.analyze_text(text) if text.strip() else None
        if not res:
            res = {"verdict_badge": "NEUTRAL", "overall_compound": 0.0,
                   "dominant_emotion": "Neutral", "theme": "General Reflection",
                   "insight_summary": "This comment has no text to analyze.",
                   "likes": [], "dislikes": [], "neutrals": []}
        meta_bits = []
        if c.get("author"):
            meta_bits.append(f"Author: {c.get('author')}")
        if c.get("rating") not in ("", None):
            meta_bits.append(f"Rating: {c.get('rating')}★")
        if c.get("date"):
            meta_bits.append(f"Date: {c.get('date')}")
        if c.get("likes") not in ("", None):
            meta_bits.append(f"Likes: {c.get('likes')}")
        plat_name = PLATFORMS.get((c.get("platform") or "").lower(), {}).get("name")
        if plat_name:
            meta_bits.append(plat_name)
        self._show_analysis_modal(
            title=f"Comment #{idx + 1} — Details",
            text=text,
            meta_lines=meta_bits,
            fallback={"verdict": res.get("verdict_badge"),
                      "compound": res.get("overall_compound"),
                      "emotion": res.get("dominant_emotion"),
                      "theme": res.get("theme"),
                      "insight": res.get("insight_summary"),
                      "liked": [x["aspect"] for x in res.get("likes", []) if x.get("aspect")],
                      "disliked": [x["aspect"] for x in res.get("dislikes", []) if x.get("aspect")],
                      "neutral": [x["aspect"] for x in res.get("neutrals", []) if x.get("aspect")],
                      "certainty": res.get("certainty", "")},
        )

    def _on_link_change(self, *_):
        try:
            url = self.link_var.get().strip()
        except (tk.TclError, AttributeError):
            return
        self.link_url = url
        t = self.theme
        plat = detect_platform(url) if url else "unknown"
        self.link_platform = plat

        for w in self.link_platform_box.winfo_children():
            w.destroy()

        if not url:
            Chip(self.link_platform_box, "No link yet", t, size=8, bold=True, padx=10, pady=5).pack(side="left")
            self.link_platform_hint.config(
                text="Supported: YouTube, Daraz, App Store, Google Play, Steam, Goodreads")
            self.link_get_btn.set_enabled(False)
        elif plat in PLATFORMS:
            info = PLATFORMS[plat]
            Chip(self.link_platform_box, info["name"], t, fg_key="accent_fg", bg_key="accent_soft",
                 border_key=None, dot=t["accent"], size=8, bold=True, padx=10, pady=5).pack(side="left")
            self.link_platform_hint.config(text=info["hint"])
            self.link_get_btn.set_enabled(not self.link_busy)
        else:
            Chip(self.link_platform_box, "Not supported yet", t, fg_key="text", bg_key="chip",
                 dot=t["neu"], size=8, bold=True, padx=10, pady=5).pack(side="left")
            self.link_platform_hint.config(
                text="Use a full page link from YouTube, Daraz, App Store, Google Play, Steam or Goodreads.")
            self.link_get_btn.set_enabled(False)

    def _set_link_status(self, text, color_key="muted"):
        try:
            self.link_status_lbl.config(text=text, fg=self.theme[color_key])
        except (tk.TclError, AttributeError, KeyError):
            pass

    def _get_link_comments(self):
        if self.link_busy:
            return
        url = self.link_var.get().strip()
        if not url:
            self._set_link_status("Paste a page link first.", "neg")
            return
        plat = detect_platform(url)
        if plat not in PLATFORMS:
            self._set_link_status("This link is not from a supported site yet.", "neg")
            return
        if plat not in ("youtube", "daraz", "appstore", "googleplay", "steam", "goodreads"):
            self._set_link_status(
                f"Downloading comments from {PLATFORMS[plat]['name']} is not free. "
                "Use Import File or Paste Text instead.", "text")
            return
        limit_txt = self.link_limit_var.get().strip()
        try:
            limit = 0 if limit_txt.lower() == "all" else int(limit_txt)
        except ValueError:
            limit = 200
        self.link_busy = True
        while not self.link_queue.empty():
            try:
                self.link_queue.get_nowait()
            except queue.Empty:
                break
        self.link_get_btn.set_enabled(False)
        self.link_get_btn.set_text("⏳  Downloading…")
        self._set_link_status(f"Connecting to {PLATFORMS[plat]['name']}…", "text")
        threading.Thread(target=self._link_worker, args=(url, limit), daemon=True).start()
        self.root.after(80, self._poll_link_queue)

    def _link_worker(self, url, limit):
        # Runs in a background thread. Only the queue is touched here.
        try:
            cb = self.link_cookie_browser if self.link_cookie_browser not in ("", "None") else None
            cf = self.link_cookiefile if self.link_cookiefile else None
            comments = fetch_comments(
                url, limit=limit, progress=lambda msg: self.link_queue.put(("progress", msg)),
                cookies_browser=cb, cookiefile=cf)
            self.link_queue.put(("done", comments, None))
        except LinkFetchError as e:
            self.link_queue.put(("done", None, str(e)))
        except Exception:
            self.link_queue.put(("done", None,
                                 "Something went wrong while downloading. Check your internet and try again."))

    def _poll_link_queue(self):
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return
        while True:
            try:
                msg = self.link_queue.get_nowait()
            except queue.Empty:
                break
            if msg[0] == "progress":
                if self.link_busy:
                    self._set_link_status(msg[1], "text")
            elif msg[0] == "done":
                self._link_done(msg[1], msg[2])
                return
        if self.link_busy:
            try:
                self.root.after(80, self._poll_link_queue)
            except tk.TclError:
                pass

    def _link_done(self, comments, error):
        self.link_busy = False
        try:
            self.link_get_btn.set_text("⬇  Get Comments")
            self._on_link_change()
        except tk.TclError:
            return
        if error:
            self._set_link_status(error, "neg")
            return
        self.link_comments = comments or []
        self.link_csv_path = None
        self._populate_link_tree()
        plat_key = self.link_comments[0].get("platform", "") if self.link_comments else ""
        plat_name = PLATFORMS.get(plat_key, {}).get("name", "the page")
        self._set_link_status(
            f"Found {len(self.link_comments)} comments from {plat_name}. "
            "Save them as CSV, or open them in Batch Import.", "pos")

    def _import_link_file(self):
        if self.link_busy:
            return
        f = filedialog.askopenfilename(
            title="Import Comments File",
            filetypes=[("Comment files", "*.csv *.tsv *.json *.txt"), ("All Files", "*.*")])
        if not f:
            return
        try:
            comments = load_comments_file(f)
        except LinkFetchError as e:
            self._set_link_status(str(e), "neg")
            return
        except Exception:
            self._set_link_status("Could not read this file. Use a CSV, JSON or TXT file with comment text.", "neg")
            return
        self.link_comments = comments
        self.link_csv_path = None
        self._populate_link_tree()
        self._set_link_status(
            f"Loaded {len(comments)} comments from {os.path.basename(f)}. "
            "Save them as CSV, or open them in Batch Import.", "pos")

    def _add_pasted_comments(self, text):
        lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        if not lines:
            return 0
        self.link_comments = [{"author": "", "comment": ln, "likes": "", "date": "", "rating": "",
                               "platform": "file", "link": ""} for ln in lines]
        self.link_csv_path = None
        self._populate_link_tree()
        self._set_link_status(
            f"Added {len(lines)} pasted comments. Save them as CSV, or open them in Batch Import.", "pos")
        return len(lines)

    def _paste_link_comments(self):
        t = self.theme
        top = tk.Toplevel(self.root)
        top.title("Paste Comments")
        top.geometry("620x460")
        top.configure(bg=t["card"])
        try:
            top.transient(self.root)
        except tk.TclError:
            pass
        pad = tk.Frame(top, bg=t["card"])
        pad.pack(fill="both", expand=True, padx=20, pady=16)
        hdr = tk.Frame(pad, bg=t["card"])
        hdr.pack(fill="x")
        tk.Label(hdr, text="PASTE COMMENTS — ONE PER LINE (REPLACES THE TABLE)", font=_font(8, "bold"),
                 fg=t["muted"], bg=t["card"]).pack(side="left")
        tk.Label(hdr, text="Enter to add  ·  Shift + Enter for a new line", font=_font(8),
                 fg=t["muted"], bg=t["card"]).pack(side="right")
        box = tk.Text(pad, height=14, font=_font(10), bg=t["input"], fg=t["text"],
                      insertbackground=t["text"], selectbackground=t["accent"],
                      selectforeground=t["on_accent"], relief="flat", wrap="word", padx=10, pady=8,
                      highlightthickness=1, highlightbackground=t["card_border"])
        box.pack(fill="both", expand=True, pady=(6, 10))

        def add():
            if self._add_pasted_comments(box.get("1.0", tk.END)):
                top.destroy()

        def newline(event=None):
            box.insert("insert", "\n")
            box.see("insert")
            return "break"

        box.bind("<Return>", lambda e: (add(), "break")[1])
        box.bind("<Shift-Return>", newline)
        btns = tk.Frame(pad, bg=t["card"])
        btns.pack(fill="x")
        PillButton(btns, "Add Comments", add, t, kind="primary", padx=16, pady=7, size=9).pack(side="right")
        PillButton(btns, "Cancel", top.destroy, t, kind="ghost", padx=14, pady=7,
                   size=9).pack(side="right", padx=(0, 8))
        box.focus_set()

    def _populate_link_tree(self):
        try:
            rows = self.link_tree.get_children()
        except (tk.TclError, AttributeError):
            return
        for row in rows:
            self.link_tree.delete(row)
        for idx, c in enumerate(self.link_comments):
            prev = c.get("comment", "")
            if len(prev) > 100:
                prev = prev[:97].rstrip() + "..."
            rating = c.get("rating", "")
            rating_txt = f"{rating}★" if rating not in ("", None) else "—"
            self.link_tree.insert("", "end", iid=str(idx), values=(
                idx + 1,
                _short(c.get("author", "") or "—", 22),
                rating_txt,
                prev,
                c.get("likes", ""),
                _short(c.get("date", "") or "—", 20),
            ))
        try:
            self.link_count_lbl.config(text=f"COMMENTS FOUND  ·  {len(self.link_comments)}")
            has = bool(self.link_comments)
            self.link_save_btn.set_enabled(has)
            self.link_batch_btn.set_enabled(has)
        except (tk.TclError, AttributeError):
            pass

    def _save_link_csv(self):
        if not self.link_comments:
            return None
        default_name = f"{self.link_platform or 'comments'}_comments.csv"
        out_f = self._ask_save_csv_path("Save Comments CSV", default_name)
        if not out_f:
            return None

        def write(p):
            with open(p, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(
                    f, fieldnames=["author", "comment", "likes", "date", "rating", "platform", "link"])
                writer.writeheader()
                for c in self.link_comments:
                    writer.writerow({
                        "author": c.get("author", ""),
                        "comment": c.get("comment", ""),
                        "likes": c.get("likes", ""),
                        "date": c.get("date", ""),
                        "rating": c.get("rating", ""),
                        "platform": c.get("platform", self.link_platform),
                        "link": c.get("link", self.link_url),
                    })
            return True

        if not self._write_csv_file(out_f, write):
            return None
        self.link_csv_path = out_f
        self._set_link_status(f"Saved {len(self.link_comments)} comments to {os.path.basename(out_f)}.", "pos")
        return out_f

    def _open_link_in_batch(self):
        if not self.link_comments:
            return
        path = self.link_csv_path
        if not path or not os.path.exists(path):
            path = self._save_link_csv()
        if not path:
            return
        self.selected_batch_file = path
        self._switch_view("batch")
        self.batch_file_lbl.config(text=f"Selected: {os.path.basename(path)}", fg=self.theme["text"])
        self.batch_run_btn.set_enabled(True)
        self._run_batch_analysis(silent=True)


def main():
    # Make text sharp on high-DPI screens (Windows)
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    app = TextMoodApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
