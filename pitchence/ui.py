"""Streamlit presentation helpers: brand CSS, stepper doors, cards, rubric table, gauge.

Every piece of document or LLM text is HTML-escaped before it is placed in markup.
"""
from __future__ import annotations

from html import escape

NAVY, CREAM, TEAL, AMBER, PEACH, RED = "#13213C", "#F6F5F0", "#1D786F", "#F0A740", "#FDE2AB", "#C2473A"
STATUS_COLOR = {"green": TEAL, "amber": AMBER, "red": RED}
SEVERITY_COLOR = {"high": RED, "medium": AMBER, "low": NAVY}
QUALITY_COLOR = {"strong": TEAL, "partial": AMBER, "evasive": RED}
SIMULATED = "Simulated, not a real investment recommendation."
MEMO_FOOTER = "Illustrative simulated output, not a real investment recommendation or commitment."

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stButton button, input, textarea {{
  font-family: 'Sora', system-ui, -apple-system, 'Segoe UI', sans-serif;
}}
[data-testid="stSidebar"] {{ background: {NAVY}; }}
[data-testid="stSidebar"] * {{ color: {CREAM} !important; }}
[data-testid="stSidebar"] .stButton button {{ background: transparent; border: 1px solid {CREAM}55; }}
.block-container {{ padding-top: 2.2rem; max-width: 1150px; }}
h1, h2, h3 {{ color: {NAVY}; letter-spacing: -0.01em; }}
.stButton button[kind="primary"] {{ background: {TEAL}; border-color: {TEAL}; color: {CREAM}; }}
.stButton button[kind="primary"]:disabled {{ opacity: .4; cursor: not-allowed; }}

.pc-banner {{ background: {NAVY}; color: {CREAM}; border-radius: 12px; padding: .45rem 1rem;
  font-size: .82rem; display: flex; justify-content: space-between; margin-bottom: 1.2rem; }}
.pc-banner b {{ color: {AMBER}; }}
.pc-card {{ background: #fff; border-radius: 12px; padding: 1rem 1.2rem; margin-bottom: .9rem;
  border: 1px solid #13213C14; box-shadow: 0 1px 2px #13213C0d; }}
.pc-card.after {{ background: {PEACH}66; }}
.pc-title {{ font-weight: 600;  margin: .1rem 0 .5rem 0; font-size: 1.02rem; color: {NAVY}; }}
.pc-pill {{ display: inline-block; border-radius: 999px; padding: .08rem .6rem; font-size: .72rem;
  font-weight: 600; color: {CREAM}; text-transform: uppercase; letter-spacing: .04em; }}
.pc-label {{ font-size: .72rem; text-transform: uppercase; letter-spacing: .06em; color: {NAVY}99;
  margin-top: .55rem; font-weight: 600; }}
.pc-quote {{ border-left: 3px solid {TEAL}; background: {CREAM}; border-radius: 0 8px 8px 0;
  padding: .45rem .7rem; margin: .35rem 0; font-size: .9rem; }}
.pc-quote .src {{ display: block; font-size: .74rem; color: {NAVY}99; margin-top: .15rem; }}
.pc-quote.before {{ border-left-color: {RED}; }}
.pc-quote.after {{ border-left-color: {TEAL}; background: {PEACH}88; }}
.pc-table {{ width: 100%; border-collapse: separate; border-spacing: 0 6px; }}
.pc-table td {{ background: #fff; padding: .55rem .7rem; vertical-align: top; font-size: .9rem; }}
.pc-table td:first-child {{ border-radius: 10px 0 0 10px; }}
.pc-table td:last-child {{ border-radius: 0 10px 10px 0; text-align: right; white-space: nowrap; }}
.pc-table th {{ text-align: left; font-size: .72rem; text-transform: uppercase; letter-spacing: .06em;
  color: {NAVY}99; padding: 0 .7rem; }}
.pc-memo {{ background: #fff; border-radius: 12px; padding: 1.3rem 1.5rem; border-top: 5px solid {NAVY}; }}
.pc-memo h3 {{ margin-top: .9rem; font-size: 1rem; }}
.pc-footer {{ font-size: .78rem; color: {NAVY}99; font-style: italic; margin-top: 1rem; }}


.pc-note {{ font-size: .82rem; color: {NAVY}bb; margin-top: .25rem; }}
.pc-flow {{ display: flex; gap: .5rem; align-items: stretch; margin-top: .3rem; }}
.pc-step {{ flex: 1; background: {CREAM}; border-radius: 10px; padding: .4rem .8rem .7rem; font-size: .9rem; }}
.pc-step.flag {{ border-top: 3px solid {RED}; }}
.pc-step.fix {{ border-top: 3px solid {TEAL}; }}
.pc-step ul {{ margin: .2rem 0 .3rem 0; padding-left: 1.1rem; }}
.pc-arrow {{ align-self: center; color: {NAVY}66; font-size: 1.2rem; }}
.pc-rule {{ margin-top: .7rem; padding-top: .5rem; border-top: 1px solid {NAVY}14; font-size: .9rem; }}
.pc-rule b {{ color: {TEAL}; }}
.pc-intro {{ background: {CREAM}; border-left: 4px solid {AMBER}; border-radius: 0 10px 10px 0;
  padding: .6rem 1rem; margin: .2rem 0 1rem 0; font-size: .95rem; }}
.pc-room {{ background: #fff; border-radius: 12px; padding: 1rem 1.1rem; height: 100%;
  border: 1px solid #13213C14; }}
.pc-room b {{ color: {NAVY}; }}
@media (max-width: 800px) {{ .pc-flow {{ flex-direction: column; }} .pc-arrow {{ transform: rotate(90deg); }} }}
</style>
"""


def pill(text: str, color: str) -> str:
    return f'<span class="pc-pill" style="background:{color}">{escape(text)}</span>'


def banner(startup: str, version_label: str | None, investor_name: str | None) -> str:
    ctx = " · ".join(x for x in [f"{startup}, {version_label.lower()}" if version_label else None,
                                 investor_name] if x)
    return f'<div class="pc-banner"><span><b>●</b> {escape(SIMULATED)}</span><span>{escape(ctx)}</span></div>'


# --- door stepper -------------------------------------------------------------

def _door_svg(state: str, light: bool = False) -> str:
    """Arch with an open door, echoing the 'n' of the wordmark. state: done | current | todo.
    light=True draws it for the cream page background instead of the navy sidebar."""
    stroke = {"done": AMBER, "current": TEAL, "todo": (NAVY + "44") if light else (CREAM + "66")}[state]
    door = {"done": AMBER, "current": TEAL, "todo": "none"}[state]
    return (f'<svg width="34" height="40" viewBox="0 0 34 40">'
            f'<path d="M4 38 V17 a13 13 0 0 1 26 0 V38" fill="none" stroke="{stroke}" stroke-width="4"/>'
            f'<path d="M12 38 V22 L20 19 V38 Z" fill="{door}" stroke="{stroke}" stroke-width="1.5"/></svg>')


# --- finding card -------------------------------------------------------------

def _quote(text: str, src: str, cls: str = "") -> str:
    return f'<div class="pc-quote {cls}">“{escape(text.strip())}”<span class="src">{escape(src)}</span></div>'


SEVERITY_WORD = {"high": "serious", "medium": "worth fixing", "low": "minor"}


def finding_card(f, advice) -> str:
    """Founder Kit format: red flag -> what the investor concludes -> do this instead."""
    sev = pill(SEVERITY_WORD.get(f.severity, f.severity), SEVERITY_COLOR.get(f.severity, NAVY))
    how = "found by a Python check of the numbers" if f.source == "rule" else \
        "found by the AI, every quote checked on its page"
    ev = "".join(_quote(e.quote, f"{e.doc} · {e.ref}") for e in f.evidence)
    steps = "".join(f"<li>{escape(s)}</li>" for s in advice.do)
    return (f'<div class="pc-card">{sev} <span class="pc-note" style="margin-left:.5rem">{escape(how)}</span>'
            f'<div class="pc-title">{escape(f.title)}</div>'
            f'<div class="pc-flow">'
            f'<div class="pc-step flag"><div class="pc-label">Red flag</div>{ev or "<div>-</div>"}</div>'
            f'<div class="pc-arrow">→</div>'
            f'<div class="pc-step"><div class="pc-label">What the investor concludes</div>'
            f'<div>{escape(f.why_it_matters)}</div></div>'
            f'<div class="pc-arrow">→</div>'
            f'<div class="pc-step fix"><div class="pc-label">Do this instead</div><ul>{steps}</ul>'
            f'<div class="pc-note"><b>In this data room:</b> {escape(f.required_action)}</div></div>'
            f'</div><div class="pc-rule"><b>Rule:</b> {escape(advice.rule)}</div></div>')


# --- top stepper -----------------------------------------------------------------

def step_door(state: str) -> str:
    """Door icon above a stepper button. state: done | current | todo."""
    return f'<div style="text-align:center;height:44px">{_door_svg(state, light=True)}</div>'


# --- rubric table ---------------------------------------------------------------

def rubric_table(criteria) -> str:
    rows = "".join(
        f'<tr><td style="width:28%"><b>{escape(c.name)}</b></td>'
        f'<td style="width:11%">{pill(c.status, STATUS_COLOR[c.status])}</td>'
        f'<td>{escape(c.reason)}</td><td><b>{c.points:g}</b> / {c.weight}</td></tr>'
        for c in criteria)
    return (f'<table class="pc-table"><tr><th>Criterion</th><th>Status</th><th>Reason</th>'
            f'<th style="text-align:right">Points</th></tr>{rows}</table>')


def delta_table(deltas) -> str:
    rows = []
    for d in deltas:
        change = (f'{pill(d.before, STATUS_COLOR[d.before])} → {pill(d.after, STATUS_COLOR[d.after])}'
                  if d.before != d.after else pill(d.after, STATUS_COLOR[d.after]))
        delta = d.points_after - d.points_before
        sign = f'<b style="color:{TEAL}">+{delta:g}</b>' if delta > 0 else \
            f'<b style="color:{RED}">{delta:g}</b>' if delta < 0 else "<span>±0</span>"
        rows.append(f'<tr><td style="width:30%"><b>{escape(d.name)}</b></td><td style="width:22%">{change}</td>'
                    f'<td>{escape(d.reason_after)}</td><td>{sign} / {d.weight}</td></tr>')
    return (f'<table class="pc-table"><tr><th>Criterion</th><th>Status</th><th>Now, because</th>'
            f'<th style="text-align:right">Change</th></tr>{"".join(rows)}</table>')


# --- gauge ------------------------------------------------------------------------

def gauge(score: float, verdict_label: str, size: int = 230) -> str:
    """Semicircle 0-100 with red/amber/teal bands at the verdict thresholds; amber number."""
    import math

    def arc(a0, a1, color):
        r, cx, cy = 90, 110, 105
        p0 = (cx - r * math.cos(math.pi * a0 / 100), cy - r * math.sin(math.pi * a0 / 100))
        p1 = (cx - r * math.cos(math.pi * a1 / 100), cy - r * math.sin(math.pi * a1 / 100))
        return (f'<path d="M{p0[0]:.1f} {p0[1]:.1f} A{r} {r} 0 0 1 {p1[0]:.1f} {p1[1]:.1f}" '
                f'stroke="{color}" stroke-width="18" fill="none"/>')

    s = max(0.0, min(100.0, score))
    ang = math.pi * s / 100
    nx, ny = 110 - 72 * math.cos(ang), 105 - 72 * math.sin(ang)
    # pill colour follows the verdict, not the score: a capped verdict (85 but Hold) must read amber
    color = next((c for word, c in (("Pass", RED), ("Hold", AMBER), ("Invest", TEAL))
                  if verdict_label.startswith(word)), RED if s < 50 else AMBER if s < 75 else TEAL)
    return (f'<div style="text-align:center"><svg width="{size}" height="{size * 0.62:.0f}" viewBox="0 0 220 136">'
            f'{arc(0, 49.6, RED + "cc")}{arc(50.4, 74.6, AMBER + "cc")}{arc(75.4, 100, TEAL + "cc")}'
            f'<line x1="110" y1="105" x2="{nx:.1f}" y2="{ny:.1f}" stroke="{NAVY}" stroke-width="4" stroke-linecap="round"/>'
            f'<circle cx="110" cy="105" r="7" fill="{NAVY}"/>'
            f'<text x="110" y="133" text-anchor="middle" font-size="26" font-weight="700" fill="{AMBER}" '
            f'font-family="Sora, sans-serif">{s:g}<tspan font-size="13" fill="{NAVY}">/100</tspan></text></svg>'
            f'<div style="margin-top:.2rem">{pill(verdict_label, color)}</div></div>')
