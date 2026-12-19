"""Small Tk canvas charts for TextMood (no extra libraries).

PieChart        - share of parts (for example Negative / Neutral / Mixed / Positive)
HBarChart       - horizontal bars (for example top liked / disliked features)
HistogramChart  - mood score bins
DotPlot         - one dot per review score, stacked in bins
FeatureDotChart - one dot per feature on a -1..+1 line
"""

import tkinter as tk


def _font(size=8, weight="normal"):
    return ("Segoe UI", size, weight)


def _wh(w):
    return max(1, w.winfo_width()), max(1, w.winfo_height())


def _text_width(text, size=8, bold=False):
    return int(len(str(text)) * size * 0.58) + (4 if bold else 0)


def _short(text, n=18):
    text = str(text)
    return text if len(text) <= n else text[:n - 2].rstrip() + ".."


class _Base(tk.Canvas):
    def __init__(self, parent, t, height=180, **kw):
        bg = parent.cget("bg")
        super().__init__(parent, bg=bg, height=height, highlightthickness=0, bd=0,
                         width=20, **kw)
        self._t = t
        self._bg = bg
        self._req_h = height
        self.bind("<Configure>", lambda e: self._draw())

    def _start(self):
        w, h = self._wh()
        try:
            self.delete("all")
        except tk.TclError:
            return None
        return w, h

    def _no_data(self, w, h, text):
        # Empty state: keep the box blank, only the title stays above it.
        return

    def _wh(self):
        w = self.winfo_width()
        h = self._req_h
        return w, h


class PieChart(_Base):
    """Donut chart with a small legend. Data: [(label, value, color), ...]."""

    def __init__(self, parent, t, height=180, total_word="reviews"):
        super().__init__(parent, t, height=height)
        self._data = []
        self._total_word = total_word

    def set_data(self, data):
        self._data = [(str(l), max(0, float(v)), c) for l, v, c in (data or [])]
        self._draw()

    def _draw(self):
        got = self._start()
        if not got:
            return
        w, h = got
        if w <= 30:
            return
        t = self._t
        active = [(l, v, c) for l, v, c in self._data if v > 0]
        total = sum(v for _, v, _ in active)
        if total <= 0:
            self._no_data(w, h, "No data to chart yet.")
            return
        r = max(20, min(h / 2 - 12, w * 0.22))
        cx, cy = r + 16, h / 2
        start = 90.0
        x0, y0, x1, y1 = cx - r, cy - r, cx + r, cy + r
        for _label, v, c in active:
            extent = -360.0 * (v / total)
            if extent <= -359.5:
                self.create_oval(x0, y0, x1, y1, fill=c, outline="")
            else:
                self.create_arc(x0, y0, x1, y1, start=start, extent=extent,
                                fill=c, outline=self._bg, width=2)
            start += extent
        hole = r * 0.56
        self.create_oval(cx - hole, cy - hole, cx + hole, cy + hole, fill=self._bg, outline="")
        self.create_text(cx, cy - 7, text=str(int(total) if total == int(total) else f"{total:.1f}"),
                         font=_font(13, "bold"), fill=t["text"])
        self.create_text(cx, cy + 11, text=self._total_word, font=_font(7),
                         fill=t["muted"])

        lx = x1 + 18
        lh = 20
        total_h = len(active) * lh
        ly = max(12, (h - total_h) / 2)
        room = w - lx - 6
        for label, v, c in active:
            pct = v / total * 100
            self.create_oval(lx, ly + 4, lx + 9, ly + 13, fill=c, outline="")
            txt = f"{label} {pct:.0f}% ({int(v) if v == int(v) else v})"
            self.create_text(lx + 15, ly + 8, text=_short(txt, 24), anchor="w",
                             font=_font(8), fill=t["text"])
            ly += lh


class HBarChart(_Base):
    """Horizontal bars. Data: [(label, value), ...] with one color or list."""

    def __init__(self, parent, t, height=170, color=None):
        super().__init__(parent, t, height=height)
        self._data = []
        self._color = color

    def set_data(self, data, color=None):
        self._data = [(str(l), max(0.0, float(v))) for l, v in (data or [])]
        if color:
            self._color = color
        self._draw()

    def _draw(self):
        got = self._start()
        if not got:
            return
        w, h = got
        if w <= 30:
            return
        t = self._t
        items = [(l, v) for l, v in self._data if v > 0]
        if not items:
            self._no_data(w, h, "No features to show yet.")
            return
        col = self._color or t["accent"]
        items = items[:5]
        mx = max(v for _, v in items) or 1.0
        row_h = min(30, (h - 14) / max(1, len(items)))
        label_w = min(130, max(78, w * 0.36))
        val_w = 34
        bar_x0 = label_w + 8
        bar_x1 = w - val_w - 6
        for i, (label, v) in enumerate(items):
            cy = 10 + i * row_h + row_h / 2
            self.create_text(0, cy, text=_short(label, 17), anchor="w", font=_font(8),
                             fill=t["text"])
            track_x1 = max(bar_x0 + 10, bar_x1)
            # track
            self.create_line(bar_x0, cy, track_x1, cy, fill=t["track"], width=8, capstyle="round")
            frac = max(0.04, v / mx)
            fill_x1 = bar_x0 + (track_x1 - bar_x0) * frac
            self.create_line(bar_x0, cy, fill_x1, cy, fill=col, width=8, capstyle="round")
            self.create_text(w, cy, text=str(int(v) if v == int(v) else v), anchor="e",
                             font=_font(8, "bold"), fill=t["muted"])


class HistogramChart(_Base):
    """Bar histogram of the four mood verdicts: Negative, Neutral, Mixed, Positive."""

    ORDER = ["NEGATIVE", "NEUTRAL", "MIXED", "POSITIVE"]
    LABELS = ["Negative", "Neutral", "Mixed", "Positive"]

    def __init__(self, parent, t, height=180):
        super().__init__(parent, t, height=height)
        self._scores = []
        self._verdicts = []

    def set_scores(self, scores):
        self._scores = [max(-1.0, min(1.0, float(s))) for s in (scores or [])]
        self._verdicts = []
        self._draw()

    def set_verdicts(self, verdicts):
        self._verdicts = [str(v).upper() for v in (verdicts or [])]
        self._scores = []
        self._draw()

    def _verdict_list(self):
        if self._verdicts:
            return self._verdicts
        out = []
        for s in self._scores:
            if s >= 0.35:
                out.append("POSITIVE")
            elif s <= -0.35:
                out.append("NEGATIVE")
            elif abs(s) < 0.05:
                out.append("NEUTRAL")
            else:
                out.append("MIXED")
        return out

    def _draw(self):
        got = self._start()
        if not got:
            return
        w, h = got
        if w <= 30:
            return
        t = self._t
        verdicts = self._verdict_list()
        if not verdicts:
            self._no_data(w, h, "No reviews to chart yet.")
            return
        counts = [sum(1 for v in verdicts if v == vd) for vd in self.ORDER]
        mx = max(counts) or 1
        pad_l, pad_r, pad_t, pad_b = 18, 10, 20, 30
        plot_w = w - pad_l - pad_r
        plot_h = h - pad_t - pad_b
        base_y = h - pad_b
        bw = plot_w / 4.0
        colors = [t["neg"], t["neutral"], t["mixed"], t["pos"]]
        self.create_line(pad_l, base_y, w - pad_r, base_y, fill=t["card_border"])
        for i, n in enumerate(counts):
            x0 = pad_l + i * bw + bw * 0.18
            x1 = pad_l + (i + 1) * bw - bw * 0.18
            bh = (n / mx) * plot_h if n else 0
            if n:
                self.create_rectangle(x0, base_y - bh, x1, base_y, fill=colors[i], outline="")
            cx = (x0 + x1) / 2
            self.create_text(cx, base_y - bh - 9, text=str(n),
                             font=_font(8, "bold"), fill=t["text"] if n else t["muted"])
            self.create_text(cx, base_y + 12, text=self.LABELS[i],
                             font=_font(7), fill=t["muted"])


class DotPlot(_Base):
    """One dot per review, grouped by mood word (Negative, Neutral, Mixed, Positive)."""

    ORDER = ["NEGATIVE", "NEUTRAL", "MIXED", "POSITIVE"]
    LABELS = ["Negative", "Neutral", "Mixed", "Positive"]

    def __init__(self, parent, t, height=170):
        super().__init__(parent, t, height=height)
        self._scores = []
        self._colors = []
        self._verdicts = []

    def set_points(self, scores, colors=None):
        self._scores = [max(-1.0, min(1.0, float(s))) for s in (scores or [])]
        self._colors = list(colors) if colors else []
        self._verdicts = []
        self._draw()

    def set_verdicts(self, verdicts, colors=None):
        self._verdicts = [str(v).upper() for v in (verdicts or [])]
        self._colors = list(colors) if colors else []
        self._scores = []
        self._draw()

    def _verdict_list(self):
        if self._verdicts:
            return self._verdicts
        out = []
        for s in self._scores:
            if s >= 0.35:
                out.append("POSITIVE")
            elif s <= -0.35:
                out.append("NEGATIVE")
            elif abs(s) < 0.05:
                out.append("NEUTRAL")
            else:
                out.append("MIXED")
        return out

    def _draw(self):
        got = self._start()
        if not got:
            return
        w, h = got
        if w <= 30:
            return
        t = self._t
        verdicts = self._verdict_list()
        if not verdicts:
            self._no_data(w, h, "No reviews to plot yet.")
            return
        pad_l, pad_r, pad_t, pad_b = 14, 14, 12, 28
        y_axis = h - pad_b
        x0, x1 = pad_l, w - pad_r
        span = max(1, x1 - x0)
        colw = span / 4.0
        self.create_line(x0, y_axis, x1, y_axis, fill=t["card_border"])
        dcol = {"POSITIVE": t["pos"], "MIXED": t["mixed"], "NEUTRAL": t["neutral"],
                "NEGATIVE": t["neg"]}
        jitter = [-0.24, 0.10, 0.26, -0.10, 0.02, 0.20, -0.20, 0.06, -0.06, 0.16, -0.16, 0.0]
        r = 2.2
        gap_y = 7.0
        avail = max(10, y_axis - pad_t - 6)
        for i, vd in enumerate(self.ORDER):
            cx = x0 + colw * (i + 0.5)
            self.create_line(cx, y_axis - 3, cx, y_axis + 3, fill=t["card_border"])
            self.create_text(cx, y_axis + 13, text=self.LABELS[i],
                             font=_font(7), fill=t["muted"])
            idxs = [k for k, v in enumerate(verdicts) if v == vd]
            if not idxs:
                continue
            step = gap_y
            if len(idxs) * step > avail:
                step = avail / len(idxs)
            for n, k in enumerate(idxs):
                y = y_axis - 6 - n * step
                dx = jitter[n % len(jitter)] * colw
                col = self._colors[k] if k < len(self._colors) else None
                col = col or dcol[vd]
                self.create_oval(cx + dx - r, y - r, cx + dx + r, y + r, fill=col, outline="")


class FeatureDotChart(_Base):
    """One dot per feature score on a -1..+1 line, with feature name."""

    def __init__(self, parent, t, height=170):
        super().__init__(parent, t, height=height)
        self._data = []

    def set_data(self, data):
        # data: [(feature_name, score)]
        self._data = sorted([(str(l), max(-1.0, min(1.0, float(s)))) for l, s in (data or [])],
                            key=lambda x: abs(x[1]), reverse=True)[:6]
        self._draw()

    def _draw(self):
        got = self._start()
        if not got:
            return
        w, h = got
        if w <= 30:
            return
        t = self._t
        if not self._data:
            self._no_data(w, h, "")
            return
        pad_l = min(140, max(86, w * 0.32))
        pad_r = 58
        x0, x1 = pad_l, w - pad_r
        span = max(10, x1 - x0)
        n = len(self._data)
        y0 = 14
        y_last = h - 22
        rowh = 0 if n <= 1 else min(28, (y_last - y0) / (n - 1))
        # axis frame
        for frac in (0.0, 0.5, 1.0):
            x = x0 + span * frac
            self.create_line(x, y0 - 2, x, y_last + 4,
                             fill=t["card_border"],
                             dash=None if frac != 0.5 else (2, 4))
        for i, (label, score) in enumerate(self._data):
            cy = y0 + i * rowh
            self.create_text(0, cy, text=_short(label, 18), anchor="w", font=_font(8),
                             fill=t["text"])
            col = t["pos"] if score > 0.05 else (t["neg"] if score < -0.05 else t["neutral"])
            px = x0 + span * ((score + 1.0) / 2.0)
            self.create_oval(px - 5, cy - 5, px + 5, cy + 5, fill=col, outline="")
            word = "Positive" if score > 0.05 else ("Negative" if score < -0.05 else "Neutral")
            self.create_text(w, cy, text=word, anchor="e", font=_font(8, "bold"),
                             fill=col)
        self.create_text(x0, y_last + 12, text="Negative", font=_font(7), fill=t["muted"])
        self.create_text(x0 + span / 2, y_last + 12, text="Neutral", font=_font(7), fill=t["muted"])
        self.create_text(x1, y_last + 12, text="Positive", anchor="e", font=_font(7),
                         fill=t["muted"])
