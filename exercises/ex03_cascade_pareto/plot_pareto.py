"""Vẽ đường Pareto (cost per resolved vs resolution rate) từ pareto.csv ra SVG.

Không cần thư viện ngoài. Chạy từ thư mục exercises/ sau khi đã chạy cascade.py:
    python ex03_cascade_pareto/cascade.py
    python ex03_cascade_pareto/plot_pareto.py   # ghi pareto.svg
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # để import cascade/common

from ex03_cascade_pareto.cascade import choose_threshold, generate_eval_dataset, large_only

GATE = 0.90

# Màu theo vai trò (palette tham chiếu của dataviz skill, light mode)
SURFACE = "#ffffff"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
SERIES_1 = "#257de0"  # cascade
SERIES_2 = "#f47230"  # baseline Sonnet-only

W, H = 760, 500
ML, MR, MT, MB = 76, 32, 78, 64
X_MIN, X_MAX = 0.0, 0.009
Y_MIN, Y_MAX = 0.80, 1.00


def sx(v: float) -> float:
    return ML + (v - X_MIN) / (X_MAX - X_MIN) * (W - ML - MR)


def sy(v: float) -> float:
    return MT + (Y_MAX - v) / (Y_MAX - Y_MIN) * (H - MT - MB)


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, s, size=12, fill=TEXT_2, anchor="start", weight="normal"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{esc(s)}</text>')


def build_svg(rows: list[dict], base: dict, best: dict) -> str:
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif" role="img" '
        f'aria-label="Đường Pareto cascade Haiku sang Sonnet: cost per resolved ticket theo resolution rate">',
        f'<rect width="{W}" height="{H}" fill="{SURFACE}"/>',
        text(ML, 30, "Cascade Haiku → Sonnet: cost vs resolution theo ngưỡng confidence", 16, TEXT, weight="600"),
        text(ML, 52, f"1.000 ticket eval giả lập · ngưỡng {best['threshold']} là điểm rẻ nhất qua gate "
                     f"{GATE:.0%}, rẻ hơn Sonnet-only "
                     f"{1 - best['cost_per_resolved'] / base['cost_per_resolved']:.0%}", 12),
    ]

    # Grid + trục (recessive)
    for i in range(0, 10, 1):
        v = i * 0.001
        if v > X_MAX + 1e-12:
            break
        x = sx(v)
        if i % 2 == 0:
            out.append(f'<line x1="{x:.1f}" y1="{MT}" x2="{x:.1f}" y2="{H - MB}" stroke="{GRID}" stroke-width="1"/>')
            out.append(text(x, H - MB + 18, f"${v:.3f}", 11, anchor="middle"))
    for k in range(5):
        v = Y_MIN + k * 0.05
        y = sy(v)
        out.append(f'<line x1="{ML}" y1="{y:.1f}" x2="{W - MR}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        out.append(text(ML - 8, y + 4, f"{v:.0%}", 11, anchor="end"))
    out.append(f'<line x1="{ML}" y1="{H - MB}" x2="{W - MR}" y2="{H - MB}" stroke="{TEXT_2}" stroke-width="1"/>')
    out.append(text((ML + W - MR) / 2, H - 20, "Cost per resolved ticket (USD)", 12, TEXT, "middle"))
    out.append(f'<text transform="translate(20,{(MT + H - MB) / 2:.1f}) rotate(-90)" font-size="12" '
               f'fill="{TEXT}" text-anchor="middle">Resolution rate</text>')

    # Eval gate
    gy = sy(GATE)
    out.append(f'<line x1="{ML}" y1="{gy:.1f}" x2="{W - MR}" y2="{gy:.1f}" stroke="{TEXT_2}" '
               f'stroke-width="1.5" stroke-dasharray="6 4"/>')
    out.append(text(W - MR - 4, gy + 16, f"Eval gate {GATE:.0%} (dưới đường = FAIL)", 11, anchor="end"))

    # Đường cascade (các ngưỡng 0.0–0.3 trùng nhau -> gộp một điểm)
    pts, seen = [], {}
    for r in rows:
        key = (r["cost_per_resolved"], r["resolution_rate"])
        seen.setdefault(key, []).append(r["threshold"])
    for (c, res), ths in seen.items():
        pts.append((c, res, ths))
    path = " ".join(f"{'M' if i == 0 else 'L'}{sx(c):.1f},{sy(res):.1f}" for i, (c, res, _) in enumerate(pts))
    out.append(f'<path d="{path}" fill="none" stroke="{SERIES_1}" stroke-width="2" stroke-linejoin="round"/>')

    for c, res, ths in pts:
        x, y = sx(c), sy(res)
        label = f"th {ths[0]:.1f}" if len(ths) == 1 else f"th {ths[0]:.1f}–{ths[-1]:.1f}"
        tip = f"{label}: resolution {res:.1%}, ${c:.5f}/resolved"
        is_best = ths[0] == best["threshold"]
        out.append(f'<g><title>{esc(tip)}</title>'
                   f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{7 if is_best else 4.5}" fill="{SERIES_1}" '
                   f'stroke="{SURFACE}" stroke-width="2"/></g>')
        if is_best:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="none" stroke="{TEXT}" stroke-width="1.5"/>')
            out.append(text(x + 16, y + 22, f"Chọn: {label}", 12, TEXT, weight="600"))
            out.append(text(x + 16, y + 37, f"{res:.1%} · ${c:.5f}", 11))
        elif ths[0] == 1.0:
            out.append(text(x - 8, y - 10, f"{label} (escalate 100%)", 11, anchor="end"))
        else:
            out.append(text(x + 9, y - 7, label, 11))

    # Baseline Sonnet-only
    bx, by = sx(base["cost_per_resolved"]), sy(base["resolution_rate"])
    out.append(f'<g><title>Sonnet-only: resolution {base["resolution_rate"]:.1%}, '
               f'${base["cost_per_resolved"]:.5f}/resolved</title>'
               f'<rect x="{bx - 5:.1f}" y="{by - 5:.1f}" width="10" height="10" fill="{SERIES_2}" '
               f'stroke="{SURFACE}" stroke-width="2" transform="rotate(45 {bx:.1f} {by:.1f})"/></g>')
    out.append(text(bx - 10, by + 22, f"Sonnet-only (baseline) ${base['cost_per_resolved']:.5f}", 11, TEXT, "end"))

    # Legend
    lx, ly = ML, 66
    out.append(f'<line x1="{lx}" y1="{ly}" x2="{lx + 18}" y2="{ly}" stroke="{SERIES_1}" stroke-width="2"/>')
    out.append(f'<circle cx="{lx + 9}" cy="{ly}" r="4" fill="{SERIES_1}"/>')
    out.append(text(lx + 24, ly + 4, "Cascade (mỗi điểm = một ngưỡng)", 11, TEXT))
    lx2 = lx + 230
    out.append(f'<rect x="{lx2 + 4}" y="{ly - 5}" width="10" height="10" fill="{SERIES_2}" '
               f'transform="rotate(45 {lx2 + 9} {ly})"/>')
    out.append(text(lx2 + 22, ly + 4, "Gọi thẳng Sonnet", 11, TEXT))

    out.append("</svg>")
    return "\n".join(out)


if __name__ == "__main__":
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "pareto.csv")
    dst = Path(sys.argv[2] if len(sys.argv) > 2 else "pareto.svg")
    with open(src, encoding="utf-8") as f:
        rows = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]
    data = generate_eval_dataset()
    base = large_only(data)
    best = choose_threshold(rows, GATE)
    dst.write_text(build_svg(rows, base, best), encoding="utf-8")
    print(f"Đã ghi {dst}")
