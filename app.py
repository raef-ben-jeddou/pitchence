"""Pitchence: stress-test your startup before investors do.

    streamlit run app.py
"""
from __future__ import annotations

import hashlib
import hmac
import os
from html import escape
from pathlib import Path

import anthropic
import streamlit as st
from PIL import Image

from pitchence import rag
from pitchence.analyst import run_analyst
from pitchence.associate import first_question, record_answer
from pitchence.compare import compare
from pitchence.demo import answer_for
from pitchence.investors import INVESTOR_IDS, load_investor
from pitchence.llm import LLMError, replay_mode, set_replay
from pitchence.parsing import list_files
from pitchence.partner import run_partner
from pitchence.pipeline import RunResult, dataroom_folder
from pitchence.scoring import VERDICT_LABELS
from pitchence import ui, voice

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
PAGES = ["Setup", "Analyst", "Associate", "Partner", "Before / After"]
ROOMS = ["Analyst", "Associate", "Partner"]
VERSION_LABEL = {"v1": "v1 · as submitted", "v2": "v2 · after the founder's fixes"}

st.set_page_config(page_title="Pitchence", page_icon=Image.open(ASSETS / "icon.png"), layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
DEFAULTS = {"step": 0, "version": "v1", "investor_id": "eu_climate_fund", "analyst": None,
            "transcript": [], "interview_over": False, "partner": None, "runs": {},
            "replay": True}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v if not isinstance(v, (dict, list)) else type(v)())
S = st.session_state


def go(step: int):
    S.step = step
    st.rerun()


def reset_rooms():
    S.analyst, S.transcript, S.interview_over, S.partner = None, [], False, None


def run_key(version: str, investor_id: str) -> str:
    return f"{version}|{investor_id}"


# Public deployment: set PITCHENCE_LIVE_PASSWORD (a Space secret) and visitors only ever replay
# recorded responses; the presenter types the code in the sidebar to unlock live AI calls.
LIVE_CODE = os.environ.get("PITCHENCE_LIVE_PASSWORD", "")


def live_locked() -> bool:
    return bool(LIVE_CODE) and not S.get("live_unlocked", False)


def llm_guard(label: str, fn, *args, **kwargs):
    """Run an LLM-backed step; on failure show a readable error and stop the page."""
    try:
        with st.spinner(label):
            return fn(*args, **kwargs)
    except (LLMError, anthropic.APIError) as e:
        if replay_mode():
            st.warning("This step isn't in the cached results (cached runs cover the demo answers only). "
                       "Use the demo answer" + (". Live answers are reserved for the presenter in this public "
                                                "demo." if live_locked() else
                                                ", or turn off **Use cached results** in the sidebar to ask "
                                                "the AI live."))
        else:
            st.error(f"The AI step failed: {e}. Try again, or turn on **Use cached results** in the sidebar.")
        st.stop()


@st.cache_resource(show_spinner=False)
def warm_rag() -> bool:
    rag.warm_async()  # loads in the background; retrieve() waits on the lock if still loading
    return True


warm_rag()


@st.cache_resource(show_spinner="Loading speech recognition…")
def voice_ready() -> bool:
    return voice.available()  # False -> no mic, text input only

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.image(str(ASSETS / "logo_dark.png"), width="stretch")
    st.caption("The room you walk into before the real one.")
    done = {i for i, ok in enumerate([S.analyst is not None,
                                      S.interview_over, S.partner is not None]) if ok}
    current = S.step - 1 if 1 <= S.step <= 3 else -1
    st.markdown(ui.door_stepper(ROOMS, current, done), unsafe_allow_html=True)

    reachable = [True, S.analyst is not None, S.analyst is not None, S.interview_over,
                 run_key("v1", S.investor_id) in S.runs and run_key("v2", S.investor_id) in S.runs]
    for i, name in enumerate(PAGES):
        if st.button(("▸ " if i == S.step else "") + name, key=f"nav{i}", disabled=not reachable[i],
                     width="stretch"):
            go(i)
    st.divider()
    if live_locked():
        S.replay = True  # public visitors replay recorded responses: no API spend
        with st.expander("Presenter"):
            code = st.text_input("Presenter code", type="password", key="presenter_code")
            if code and hmac.compare_digest(code, LIVE_CODE):
                S.live_unlocked = True
                st.rerun()
            elif code:
                st.caption("Wrong code.")
    else:
        S.replay = st.toggle("Use cached results", value=S.replay,
                             help="Replay recorded AI responses: instant, identical every time, works "
                                  "offline. Turn off to call the AI live (needed for answers you type yourself).")
    set_replay(S.replay)  # per session (this thread), read by llm.call_json on every call
    st.caption(f"Data room: **{S.version}**  \nInvestor: **{load_investor(S.investor_id).name}**")
    if st.button("Start over", width="stretch"):
        for k in DEFAULTS:
            del S[k]
        st.rerun()
    st.caption(ui.SIMULATED)

inv = load_investor(S.investor_id)
st.markdown(ui.banner(S.version if S.step else None, inv.name if S.step else None), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# 0. Setup
# ---------------------------------------------------------------------------
if S.step == 0:
    st.image(str(ASSETS / "logo_light.png"), width=330)
    st.markdown("## Stress-test your startup before investors do.")
    st.markdown("Pitchence reads your data room like an investor would, challenges you in a simulated "
                "due-diligence meeting, then scores the investment case on the investor's own rubric.")

    left, right = st.columns([1, 2], gap="large")
    with left:
        st.markdown("#### 1 · Data room")
        version = st.radio("Data room", ["v1", "v2"], format_func=VERSION_LABEL.get,
                           index=["v1", "v2"].index(S.version), label_visibility="collapsed")
        if version != S.version:
            S.version = version
            reset_rooms()
        st.markdown("**TerraVolt** · fictional perovskite-silicon tandem solar startup, Sousse")
        for f in list_files(dataroom_folder(S.version)):
            st.markdown(f"📄 `{f}`")
    with right:
        st.markdown("#### 2 · Investor")
        cols = st.columns(3)
        for col, inv_id in zip(cols, INVESTOR_IDS):
            i = load_investor(inv_id)
            ticket = dict(i.sections()).get("Ticket and stage", "")
            with col:
                selected = inv_id == S.investor_id
                with st.container(border=True):
                    st.markdown(f"**{i.name}**")
                    st.caption(ticket.split(".")[0] + ".")
                    st.caption("Weighs most: " + ", ".join(
                        c.name for c in sorted(i.rubric.criteria, key=lambda c: -c.weight)[:2]))
                    if st.button("Selected" if selected else "Choose", key=f"inv_{inv_id}",
                                 type="primary" if selected else "secondary", width="stretch"):
                        if not selected:
                            S.investor_id = inv_id
                            reset_rooms()
                        st.rerun()

    st.write("")
    if st.button("Enter the Analyst's room →", type="primary"):
        reset_rooms()
        go(1)

# ---------------------------------------------------------------------------
# 1. Analyst
# ---------------------------------------------------------------------------
elif S.step == 1:
    if S.analyst is None:
        S.analyst = llm_guard("The Analyst is reading every page of the data room…",
                              run_analyst, dataroom_folder(S.version))
    a = S.analyst
    st.markdown("## The Analyst's room")
    st.caption("Claims are pulled from every file, cross-checked with Python rules and checked against "
               "the technical evidence. No source, no warning: a finding is shown only if every quote it "
               "cites is found on the cited page.")
    m = st.columns(4)
    m[0].metric("Files reviewed", len(a.files))
    m[1].metric("Claims extracted", len(a.claims))
    m[2].metric("Findings", len(a.findings))
    m[3].metric("High severity", sum(f.severity == "high" for f in a.findings))

    if not a.findings:
        st.success("No inconsistencies found: every claim checked is supported by the documents.")
    for f in a.findings:
        st.markdown(ui.finding_card(f), unsafe_allow_html=True)

    with st.expander(f"Grounding validator · {len(a.dropped)} finding(s) dropped"):
        if a.dropped:
            for f, why in a.dropped:
                st.markdown(f"- **{escape(f.title)}**: {escape(why)}")
        else:
            st.write("None: every finding cited text that exists on its page.")
    with st.expander("Claims extracted from the deck"):
        for c in a.claims:
            st.markdown(f"- `{c.metric}` **{escape(c.value)}** · {c.doc} {c.ref}: “{escape(c.quote)}”")

    if st.button("Enter the Associate's room →", type="primary"):
        go(2)

# ---------------------------------------------------------------------------
# 2. Associate
# ---------------------------------------------------------------------------
elif S.step == 2:
    a = S.analyst
    if not S.transcript:
        S.transcript = [first_question(a.findings)]
    st.markdown("## The Associate's room")
    st.caption(f"An associate at the {inv.name} questions you, one question at a time, using the "
               "Analyst's findings and the investor's thesis. Answer as the founder.")
    show_grades = st.toggle("Show the Associate's assessment of each answer", value=True)

    for t in S.transcript:
        if t.role == "associate":
            with st.chat_message("assistant", avatar=str(ASSETS / "icon.png")):
                st.markdown(t.text)
        else:
            with st.chat_message("user", avatar="🧑‍💼"):
                st.markdown(t.text)
                if show_grades and t.quality:
                    st.markdown(f'{ui.pill(t.quality, ui.QUALITY_COLOR[t.quality])} '
                                f'<span class="pc-note">{escape(t.note or "")}</span>',
                                unsafe_allow_html=True)

    def answer(text: str):
        nxt = llm_guard("The Associate is weighing your answer…", record_answer,
                        S.investor_id, a.findings, S.transcript, text)
        if nxt is None:
            S.interview_over = True

    if not S.interview_over:
        given = [t.text for t in S.transcript if t.role == "founder"]
        c1, c2, c3 = st.columns(3)
        if c1.button("Use the demo answer", width="stretch"):
            answer(answer_for(S.version, S.transcript[-1].topic, given))
            st.rerun()
        if c2.button("Auto-complete with demo answers", width="stretch"):
            while not S.interview_over:
                given = [t.text for t in S.transcript if t.role == "founder"]
                answer(answer_for(S.version, S.transcript[-1].topic, given))
            st.rerun()
        if c3.button("End the interview", width="stretch",
                     disabled=not any(t.role == "founder" for t in S.transcript)):
            S.interview_over = True
            st.rerun()
        if live_locked():
            st.caption("This public demo replays the recorded founder answers. "
                       "Answering in your own words is enabled in the live presentation.")
        elif voice_ready():
            turn = len(S.transcript)  # new recorder per question, so it resets after each answer
            audio = st.audio_input("Or answer by voice", key=f"mic_{turn}")
            if audio is not None:
                data = audio.getvalue()
                digest = hashlib.sha256(data).hexdigest()
                if S.get("voice_digest") != digest:  # transcribe each recording once, not on every rerun
                    try:
                        with st.spinner("Transcribing…"):
                            S.voice_text = voice.transcribe(data)
                    except Exception as e:  # noqa: BLE001
                        S.voice_text = ""
                        st.warning(f"Couldn't read that recording ({e}). Try again or type your answer.")
                    S.voice_digest = digest
                if S.get("voice_text"):
                    # keyed by recording: a keyed widget keeps its old text, so a re-recording needs a new key
                    spoken = st.text_area("Check the transcript, then send", S.voice_text,
                                          key=f"vt_{digest[:12]}")
                    if st.button("Send spoken answer", type="primary", disabled=not spoken.strip()):
                        answer(spoken.strip())  # on failure this stops the page, keeping the transcript
                        S.voice_text = ""
                        st.rerun()
                elif S.get("voice_digest") == digest:
                    st.caption("No speech heard in that recording. Try again, closer to the mic.")
            if replay_mode():
                st.caption("Spoken and typed answers are answered live: turn off **Use cached results** first.")
        typed = None if live_locked() else st.chat_input("Answer as the founder…")
        if typed:
            answer(typed)
            st.rerun()
    else:
        st.success("Interview complete. The Partner will now review the case.")
        if st.button("Enter the Partner's room →", type="primary"):
            go(3)

# ---------------------------------------------------------------------------
# 3. Partner
# ---------------------------------------------------------------------------
elif S.step == 3:
    a = S.analyst
    if S.partner is None:
        S.partner = llm_guard("The Partner is writing the investment committee memo…", run_partner,
                              S.investor_id, a.files, a.findings, S.transcript)
    key = run_key(S.version, S.investor_id)
    if key not in S.runs:
        # built from plain dicts so it survives Streamlit reloading the pitchence modules
        S.runs[key] = RunResult.model_validate({
            "version": S.version, "investor_id": S.investor_id,
            "folder": str(dataroom_folder(S.version)), "analyst": a.model_dump(),
            "transcript": [t.model_dump() for t in S.transcript], "partner": S.partner.model_dump()})
    p = S.partner
    label = VERDICT_LABELS.get(p.verdict or "", "-")

    st.markdown("## The Partner's room")
    left, right = st.columns([1, 2], gap="large")
    with left:
        st.markdown(ui.gauge(p.score, label), unsafe_allow_html=True)
        st.caption("The score is computed in Python, not by the AI: each criterion earns 100% (green), "
                   "50% (amber) or 0% (red) of its weight. Under 50: Pass. 50 to 74: Hold. 75 and above: "
                   "Invest, unless a criterion weighing 15 or more is red.")
    with right:
        def bullets(items):
            return "<ul>" + "".join(f"<li>{escape(i)}</li>" for i in items) + "</ul>"
        conditions = "<ol>" + "".join(
            f"<li>{escape(c.lstrip('0123456789. -'))}</li>" for c in p.conditions_for_reconsideration) + "</ol>"
        st.markdown(
            f'<div class="pc-memo"><div class="pc-label">Investment committee memo · {escape(inv.name)}</div>'
            f'<h2 style="margin:.2rem 0">TerraVolt <span style="font-weight:400">· fictional startup</span></h2>'
            f'<div>{ui.pill(label, ui.TEAL if p.verdict == "Invest" else ui.AMBER if p.verdict == "Hold" else ui.RED)}'
            f' <span class="pc-note">Data room {S.version}</span></div>'
            f'<h3>Investment thesis alignment</h3><div>{escape(p.thesis_alignment)}</div>'
            f'<h3>Strengths</h3>{bullets(p.strengths)}'
            f'<h3>Principal concerns</h3>{bullets(p.principal_concerns)}'
            f'<h3>Conditions for reconsideration</h3>{conditions}'
            f'<div class="pc-footer">{escape(ui.MEMO_FOOTER)}</div></div>', unsafe_allow_html=True)

    st.markdown("### Rubric")
    st.markdown(ui.rubric_table(p.criteria), unsafe_allow_html=True)
    st.write("")

    has_v1 = run_key("v1", S.investor_id) in S.runs
    has_v2 = run_key("v2", S.investor_id) in S.runs
    if S.version == "v1":
        st.info("The founder has fixed the data room. Load version 2, answer the TRL question again, "
                "and re-run every room with the same rubric.")
        if st.button("Fix and re-run with data room v2 →", type="primary"):
            S.version = "v2"
            reset_rooms()
            go(1)
    if has_v1 and has_v2 and st.button("See the before and after →", type="primary"):
        go(4)

# ---------------------------------------------------------------------------
# 4. Before / After
# ---------------------------------------------------------------------------
elif S.step == 4:
    r1, r2 = S.runs.get(run_key("v1", S.investor_id)), S.runs.get(run_key("v2", S.investor_id))
    if not (r1 and r2):
        st.info("Run both data rooms with this investor first.")
        st.stop()
    c = compare(r1, r2)

    st.markdown("## Before and after")
    st.caption(f"Same investor ({inv.name}), same rubric, re-scored.")
    g1, mid, g2 = st.columns([2, 1, 2])
    with g1:
        st.markdown('<div style="text-align:center" class="pc-label">Before · v1</div>', unsafe_allow_html=True)
        st.markdown(ui.gauge(c.score_before, c.verdict_label_before), unsafe_allow_html=True)
    with mid:
        st.markdown(f'<div style="text-align:center;margin-top:3.2rem;font-size:2.3rem;font-weight:700;'
                    f'color:{ui.TEAL}">+{c.score_after - c.score_before:g}</div>'
                    f'<div style="text-align:center" class="pc-note">points</div>', unsafe_allow_html=True)
    with g2:
        st.markdown('<div style="text-align:center" class="pc-label">After · v2</div>', unsafe_allow_html=True)
        st.markdown(ui.gauge(c.score_after, c.verdict_label_after), unsafe_allow_html=True)

    st.markdown("### Each criterion")
    st.markdown(ui.delta_table(c.criteria), unsafe_allow_html=True)

    if c.answer:
        st.markdown("### The live re-answer")
        st.caption(c.answer.question_before)
        b, af = st.columns(2)
        for col, cls, title, text, q, note in [
            (b, "pc-card", "Before", c.answer.answer_before, c.answer.quality_before, c.answer.note_before),
            (af, "pc-card after", "After", c.answer.answer_after, c.answer.quality_after, c.answer.note_after)]:
            col.markdown(f'<div class="{cls}"><div class="pc-label">{title}</div>“{escape(text)}”<div style="margin-top:.5rem">'
                         f'{ui.pill(q or "-", ui.QUALITY_COLOR.get(q, ui.NAVY))} '
                         f'<span class="pc-note">{escape(note or "")}</span></div></div>', unsafe_allow_html=True)

    st.markdown("### What was wrong, how it was found, what changed")
    for f in c.flaws:
        status = ui.pill("resolved", ui.TEAL) if f.resolved else ui.pill("still open", ui.RED)
        changes = "".join(
            f'<div class="pc-note" style="margin-top:.4rem">{escape(ch.doc)} · {escape(ch.ref)}</div>'
            f'{ui._quote(ch.before, "before", "before")}{ui._quote(ch.after, "after", "after")}'
            for ch in f.changes)
        st.markdown(
            f'<div class="pc-card">{status}<div class="pc-title">{escape(f.title)}</div>'
            f'<div class="pc-label">The original weakness</div><div>{escape(f.original_weakness)}</div>'
            f'<div class="pc-label">How the AI found it</div><div>{escape(f.how_found)}</div>'
            f'<div class="pc-label">What the founder changed</div>{changes or "<div>-</div>"}'
            f'<div class="pc-label">Why it holds up better</div><div>{escape(f.why_stronger)}</div></div>',
            unsafe_allow_html=True)
    st.markdown(f'<div class="pc-footer">{escape(ui.MEMO_FOOTER)}</div>', unsafe_allow_html=True)
