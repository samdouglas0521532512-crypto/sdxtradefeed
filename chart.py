"""Draws the trade chart (Sam's grey look) from the candles the scanner sends with each new trade."""
import io
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from zoneinfo import ZoneInfo

BG, BOX, INK = "#C8C6C5", "#A9A7A6", "#1E1E1E"
UPC, DNC, DOT = "#F4F4F2", "#262626", "#8C8A89"
UK = ZoneInfo("Europe/London")


def _fmt(x: float, pip: float) -> str:
    dec = 2 if pip >= 0.01 else 5 if pip < 0.001 else 3
    return f"{x:.{dec}f}"


def _num(x: float) -> str:
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def _tfl(tf: int) -> str:
    return f"H{tf // 60}" if tf >= 60 and tf % 60 == 0 else f"M{tf}"


def draw(d: dict) -> bytes:
    """Grey chart in Sam's style: black and white candles, a grey trade box, and
    'M5 SL / Entry / Risk free / TP' labels on the right."""
    rows = [tuple(float(v) for v in c.split(",")) for c in str(d["candles"]).split(";") if c.count(",") == 3]
    pip = float(d.get("pip") or 0.1)
    tf = int(str(d.get("tf", "15")) or 15)
    e, sl, tp, rf = (float(d[k]) for k in ("entry", "sl", "tp", "rf"))
    lvl = float(d["lvl"]) if d.get("lvl") not in (None, "") else None
    n = len(rows)
    ahead = 22
    risk = abs(e - sl) or pip
    tfl = _tfl(tf)

    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=110)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)

    x0, x1 = n - 1, n - 1 + ahead
    # the trade box, SL to TP, like a TradingView position tool
    ax.add_patch(Rectangle((x0, min(sl, tp)), ahead, abs(tp - sl), facecolor=BOX, alpha=0.75, edgecolor="none", zorder=1))
    ax.text(x0 + ahead / 2, (e + tp) / 2, "SDX", fontsize=34, color="white", alpha=0.45, ha="center", va="center",
            fontweight="bold", zorder=2)
    # entry level carried back across the chart, dotted
    ax.plot([0, x0], [e, e], color=DOT, linewidth=0.9, linestyle=(0, (1, 3)), zorder=1)
    if lvl is not None:
        ax.plot([max(0, n - 40), x0], [lvl, lvl], color=INK, linewidth=0.9, zorder=1)

    for i, (o, h, l, c) in enumerate(rows):
        ax.plot([i, i], [l, h], color=DNC, linewidth=1, zorder=3)
        ax.add_patch(Rectangle((i - 0.33, min(o, c)), 0.66, max(abs(c - o), pip * 0.3),
                               facecolor=UPC if c >= o else DNC, edgecolor=DNC, linewidth=0.8, zorder=4))

    ax.plot([x0, x1], [sl, sl], color=INK, linewidth=1.1, zorder=5)
    ax.plot([x0, x1], [e, e], color=INK, linewidth=1.1, zorder=5)
    ax.plot([x0, x1], [tp, tp], color=INK, linewidth=1.1, zorder=5)
    if rf > 0:
        ax.plot([x0, x1], [rf, rf], color=INK, linewidth=1.1, linestyle=(0, (5, 4)), zorder=5)

    labels = [(sl, f"{tfl} SL {_fmt(sl, pip)} ({_num(abs(e - sl) / pip)} pips)"),
              (e, f"{tfl} Entry {_fmt(e, pip)}"),
              (tp, f"{tfl} TP {_fmt(tp, pip)} ({_num(abs(tp - e) / risk)}R)")]
    if rf > 0:
        labels.append((rf, f"{tfl} Risk free {_fmt(rf, pip)} ({_num(abs(rf - e) / risk)}R)"))
    for y, t in labels:
        ax.text(x1 + 0.8, y, t, fontsize=9, color=INK, va="center", ha="left", zorder=6)

    lows = [r[2] for r in rows] + [sl, tp]
    highs = [r[1] for r in rows] + [sl, tp]
    pad = (max(highs) - min(lows)) * 0.08
    ax.set_ylim(min(lows) - pad, max(highs) + pad)
    ax.set_xlim(-1, x1 + 16)
    ax.set_xticks([])
    ax.set_yticks([])
    for side in ("top", "left", "bottom", "right"):
        ax.spines[side].set_visible(False)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=BG)
    plt.close(fig)
    return buf.getvalue()


def demo_candles(price: float, side: str, pip: float, n: int = 60):
    """Made-up candles for the example trade: a swing, a pullback, a run back into it,
    a failed break (wick past, close back inside), then the entry candle closing at `price`.
    Returns (candles, swing level, SL at the wick tip)."""
    import random
    rnd = random.Random(11)
    d = -1 if side == "sell" else 1          # trade direction
    u = -d                                    # direction price travels into the swing
    step = 9 * pip
    path = []
    c = 0.0
    for i in range(n - 2):
        if i < 26:
            drift = u * 0.9
        elif i < 42:
            drift = -u * 0.8
        else:
            drift = u * 0.75
        o = c
        c = o + drift * step + rnd.uniform(-0.8, 0.8) * step
        h, l = max(o, c) + rnd.random() * step * 0.5, min(o, c) - rnd.random() * step * 0.5
        path.append([o, h, l, c])
    # the swing: extreme of the first leg; keep the run back just short of it
    swing = max(r[1] for r in path[:30]) if u == 1 else min(r[2] for r in path[:30])
    for r in path[30:]:
        if u == 1:
            r[1] = min(r[1], swing - step * 0.4); r[3] = min(r[3], r[1]); r[0] = min(r[0], r[1])
        else:
            r[2] = max(r[2], swing + step * 0.4); r[3] = max(r[3], r[2]); r[0] = max(r[0], r[2])
    o = path[-1][3]
    fb_close = swing - u * step * 0.8
    tip = swing + u * step * 1.6
    fb = [o, max(o, fb_close, tip), min(o, fb_close, tip), fb_close]
    en_close = fb_close - u * step * 1.4
    en = [fb_close, max(fb_close, en_close) + (step * 0.3 if u == -1 else step * 0.2), min(fb_close, en_close) - (step * 0.2 if u == -1 else step * 0.3), en_close]
    rows = path + [fb, en]
    shift = price - en_close
    rows = [[v + shift for v in r] for r in rows]
    swing += shift
    sl = (max(fb[1], en[1]) if u == 1 else min(fb[2], en[2])) + shift
    return ";".join(",".join(f"{v:.5f}" for v in r) for r in rows), swing, sl
