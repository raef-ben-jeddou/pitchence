"""Pitchence: stress-test your startup before investors do.

    streamlit run app.py
"""
from __future__ import annotations

import hashlib
import hmac
import os
import shutil
import uuid
from html import escape
from pathlib import Path

import anthropic
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

from pitchence import rag
from pitchence.advice import advice_for
from pitchence.analyst import run_analyst
from pitchence.associate import first_question, record_answer
from pitchence.compare import compare
from pitchence.demo import answer_for
from pitchence.investors import INVESTOR_IDS, load_investor
from pitchence.llm import LLMError, replay_mode, set_cache_dir, set_replay
from pitchence.parsing import list_files
from pitchence.partner import run_partner
from pitchence.pipeline import RunResult, dataroom_folder
from pitchence.scoring import VERDICT_LABELS
from pitchence import ui, uploads, voice

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
PAGES = ["Start", "Analyst", "Associate", "Partner & Committee", "Before / After"]
VERSION_LABEL = {"v1": "Before fixes", "v2": "After fixes"}
VERSION_HELP = {"v1": "The data room as the founder first sent it, with five problems an investor would catch.",
                "v2": "The same data room after the founder fixed what the Analyst found."}
REPLAY_TOGGLE = "Replay the recorded demo"

st.set_page_config(page_title="Pitchence", page_icon=Image.open(ASSETS / "icon.png"), layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------
DEFAULTS = {"step": 0, "version": "v1", "investor_id": "eu_climate_fund", "analyst": None,
            "transcript": [], "interview_over": False, "partner": None, "runs": {},
            "replay": True, "source": "example", "startup": "TerraVolt", "upload_dirs": {},
            "await_fixed": False}
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v if not isinstance(v, (dict, list)) else type(v)())
S = st.session_state
S.setdefault("session_id", uuid.uuid4().hex)  # names this visitor's upload folder

UPLOADS = ROOT / "uploads"              # founders' files: git-ignored, one folder per session
UPLOAD_CACHE = ROOT / "cache" / "uploads"  # their AI responses, kept apart from the demo recordings


def is_upload() -> bool:
    return S.source == "upload"


def folder(version: str) -> Path:
    return Path(S.upload_dirs[version]) if is_upload() else dataroom_folder(version)


def go(step: int):
    S.step = step
    S.scroll_top = True  # Streamlit keeps the scroll position across reruns; a new room starts at the top
    st.rerun()


def scroll_to_top_if_needed():
    if S.pop("scroll_top", False):
        # components run in a same-origin iframe, so they can reach the app page itself
        components.html("<script>const d = window.parent.document;"
                        "for (const el of d.querySelectorAll('[data-testid=\"stMain\"], section.main, "
                        "[data-testid=\"stAppViewContainer\"]')) el.scrollTo(0, 0);"
                        "window.parent.scrollTo(0, 0);</script>", height=0)


def reset_rooms():
    S.analyst, S.transcript, S.interview_over, S.partner = None, [], False, None


def run_key(version: str, investor_id: str) -> str:
    return f"{S.source}|{version}|{investor_id}"


def interactive() -> bool:
    """Can this visitor type or speak answers? Always for their own data room; for the
    TerraVolt example only when not locked to the recorded demo."""
    return is_upload() or not live_locked()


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
        if is_upload():
            st.error(f"The AI step failed: {e}. Try again in a moment.")
        elif replay_mode():
            st.warning("This step isn't in the recorded demo (it covers the demo answers only). "
                       "Use the demo answer" + (". Live answers are reserved for the presenter in this public "
                                                "demo." if live_locked() else
                                                f", or turn off **{REPLAY_TOGGLE}** in the sidebar to ask "
                                                "the AI live."))
        else:
            st.error(f"The AI step failed: {e}. Try again, or turn on **{REPLAY_TOGGLE}** in the sidebar.")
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
    st.markdown(f"**Startup:** {escape(S.startup)}{' (your data room)' if is_upload() else ' (fictional example)'}"
                f"  \n**Data room:** {VERSION_LABEL[S.version]}  \n"
                f"**Investor:** {load_investor(S.investor_id).name}")
    if st.button("Start over", width="stretch"):
        shutil.rmtree(UPLOADS / S.session_id, ignore_errors=True)  # don't keep a founder's files
        for k in DEFAULTS:
            del S[k]
        st.rerun()
    st.divider()
    if is_upload():
        S.replay = False  # a founder's own documents are always analysed live
        st.caption("Your data room is analysed live by the AI.")
    elif live_locked():
        S.replay = True  # public visitors replay recorded responses: no API spend
        with st.expander("Presenter"):
            code = st.text_input("Presenter code", type="password", key="presenter_code")
            if code and hmac.compare_digest(code, LIVE_CODE):
                S.live_unlocked = True
                st.rerun()
            elif code:
                st.caption("Wrong code.")
    else:
        S.replay = st.toggle(REPLAY_TOGGLE, value=S.replay,
                             help="On: the AI's recorded responses are replayed, instant and identical every "
                                  "time, even offline. Off: the AI answers live (needed for answers you type "
                                  "or speak yourself).")
    set_replay(S.replay)  # per session (this thread), read by llm.call_json on every call
    set_cache_dir(UPLOAD_CACHE if is_upload() else None)  # same: per session
    st.caption(ui.SIMULATED)

inv = load_investor(S.investor_id)
st.markdown(ui.banner(S.startup, VERSION_LABEL[S.version] if S.step else None, inv.name if S.step else None),
            unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Top stepper: one room per screen. A step that can't be opened yet says why.
# ---------------------------------------------------------------------------
both_runs = run_key("v1", S.investor_id) in S.runs and run_key("v2", S.investor_id) in S.runs
done = [S.step > 0, S.analyst is not None, S.interview_over, S.partner is not None, both_runs]
locked_why = [None,
              None if S.analyst is not None else "Press Start first.",
              None if S.analyst is not None else "Open the Analyst's room first.",
              None if S.interview_over else "Finish the Associate's interview first.",
              None if both_runs else "Run the rooms before and after fixes, with the same investor, first."]
for i, col in enumerate(st.columns([0.8, 1, 1, 1.45, 1.1])):
    with col:
        state = "current" if i == S.step else "done" if done[i] else "todo"
        if i:  # Start has no door
            st.markdown(ui.step_door(state), unsafe_allow_html=True)
        else:
            st.markdown('<div style="height:44px"></div>', unsafe_allow_html=True)
        if st.button(f"{i}. {PAGES[i]}" if i else PAGES[i], key=f"nav{i}", width="stretch",
                     type="primary" if i == S.step else "secondary",
                     disabled=locked_why[i] is not None, help=locked_why[i]):
            go(i)


scroll_to_top_if_needed()


def back_button():
    if st.button("← Back", key="back"):
        go(S.step - 1)

# ---------------------------------------------------------------------------
# 0. Setup
# ---------------------------------------------------------------------------
if S.step == 0:
    st.markdown("## Investors decide in four rooms. Most founders practise only one.")
    st.markdown("Your pitch is one check out of several before a fund says yes. Pitchence walks your "
                "startup through the rooms where the deal is really decided, so you find the problems "
                "before an investor does.")

    rooms = [("1 · The Analyst", "checks your numbers and documents",
              "Do the deck, the financial model and the reports say the same thing?"),
             ("2 · The Associate", "asks the hardest questions",
              "Can the founder answer with evidence, or only with promises?"),
             ("3 · The Partner & Committee", "decide",
              "Does the case fit this investor? Scored on their own rubric.")]
    for col, (name, what, q) in zip(st.columns(3), rooms):
        col.markdown(f'<div class="pc-room"><b>{name}</b><div class="pc-note">{what}</div>'
                     f'<div style="margin-top:.5rem">{q}</div></div>', unsafe_allow_html=True)

    st.write("")

    def investor_picker():
        for col, inv_id in zip(st.columns(3), INVESTOR_IDS):
            i = load_investor(inv_id)
            ticket = dict(i.sections()).get("Ticket and stage", "")
            with col:
                selected = inv_id == S.investor_id
                with st.container(border=True):
                    st.markdown(f"**{i.name}**")
                    st.caption(ticket.split(".")[0] + ".")
                    st.caption("Cares most about: " + ", ".join(
                        c.name for c in sorted(i.rubric.criteria, key=lambda c: -c.weight)[:2]))
                    if st.button("Selected" if selected else "Choose", key=f"inv_{inv_id}",
                                 type="primary" if selected else "secondary", width="stretch"):
                        if not selected:
                            S.investor_id = inv_id
                            reset_rooms()
                        st.rerun()

    def upload_panel(version: str):
        """Upload a data room (v1: as it is, v2: after the founder's fixes) and run it live."""
        if version == "v1":
            name = st.text_input("Startup name", value=S.startup if is_upload() else "",
                                 placeholder="e.g. Qamar Hydro", max_chars=60)
        else:
            name = S.startup
        files = st.file_uploader("Data room files (PDF or Excel)", type=["pdf", "xlsx"],
                                 accept_multiple_files=True, key=f"up_{version}")
        chosen = []
        options = list(uploads.DOC_TYPES)
        for f in files or []:
            t = st.selectbox(f"What is **{f.name}**?", options,
                             index=options.index(uploads.guess_doc_type(f.name)),
                             format_func=lambda k: uploads.DOC_TYPES[k][0], key=f"type_{version}_{f.file_id}")
            chosen.append((f, t))
        issues = uploads.problems([(f.name, f.size, t) for f, t in chosen])
        if not name.strip():
            issues.insert(0, "Give your startup a name.")
        if files and issues:
            st.warning("\n".join(f"- {p}" for p in issues))
        with st.expander("What the Analyst expects in each file"):
            st.markdown(
                "- **Pitch deck** (PDF, required): figures such as revenue, the amount raised and the "
                "technology readiness are read from it.\n"
                "- **Financial model** (Excel): on the first sheet, a header row with the years "
                "(2025, 2026…) and a row labelled **Total revenue**.\n"
                "- **Technical report or test results** (PDF): compared with the deck's claims.\n"
                "- **Use of funds** (Excel): on the first sheet, one line per use: label in column A, "
                "amount in column B, milestone in column C.\n"
                "- **Cap table** (PDF or Excel).\n\n"
                "A missing document is a red flag, as it would be for an investor. Your files are kept "
                "only for this session and deleted when you press **Start over**.")
        label = "Analyse my data room →" if version == "v1" else "Analyse the fixed version →"
        if st.button(label, type="primary", disabled=bool(issues), key=f"run_{version}"):
            dest = UPLOADS / S.session_id / version
            uploads.save_dataroom([(f.name, f.getvalue(), t) for f, t in chosen], dest)
            if version == "v1":  # a new startup: forget the previous upload's runs
                S.runs = {k: r for k, r in S.runs.items() if not k.startswith("upload|")}
                S.upload_dirs = {}
            S.source, S.startup, S.version, S.await_fixed = "upload", name.strip(), version, False
            S.upload_dirs[version] = str(dest)
            reset_rooms()
            go(1)

    if S.await_fixed:
        st.markdown(f"### Upload the fixed version of {escape(S.startup)}")
        st.caption(f"Same investor ({inv.name}), same criteria. Upload the whole data room again, "
                   "with your fixes, and every room runs again so you can compare.")
        upload_panel("v2")
        if st.button("Cancel"):
            S.await_fixed = False
            st.rerun()
        st.stop()

    st.markdown("### 1 · Choose the investor")
    investor_picker()
    st.markdown("### 2 · Choose the startup")
    left, right = st.columns([3, 2], gap="large")
    with left, st.container(border=True):
        st.markdown("#### Your own startup")
        st.caption("Upload your data room. The AI reads it live, and you answer the Associate yourself, "
                   "by typing or speaking.")
        upload_panel("v1")
    with right, st.container(border=True):
        st.markdown("#### Or see an example")
        st.markdown("**TerraVolt**, a fictional solar startup from Sousse, with five problems an investor "
                    "would catch. Recorded, so it runs instantly.")
        version = st.radio("Data room", ["v1", "v2"], format_func=VERSION_LABEL.get,
                           captions=[VERSION_HELP["v1"], VERSION_HELP["v2"]],
                           index=["v1", "v2"].index(S.version), key="example_version")
        st.caption("Files: " + ", ".join(list_files(dataroom_folder(version))))
        if st.button("Start the TerraVolt example →", type="secondary" if is_upload() else "primary"):
            S.source, S.startup, S.version = "example", "TerraVolt", version
            reset_rooms()
            go(1)

# ---------------------------------------------------------------------------
# 1. Analyst
# ---------------------------------------------------------------------------
elif S.step == 1:
    if S.analyst is None:
        S.analyst = llm_guard("The Analyst is reading every page of the data room…",
                              run_analyst, folder(S.version))
    a = S.analyst
    st.markdown("## 1 · The Analyst's room")
    st.markdown('<div class="pc-intro"><b>What this room checks:</b> do the deck, the financial model and '
                'the technical reports say the same thing, and is every claim backed by a document? '
                'A red flag is shown only if every quote it cites is found on the page it names.</div>',
                unsafe_allow_html=True)
    m = st.columns(4)
    m[0].metric("Documents read", len(a.files))
    m[1].metric("Numbers and claims checked", len(a.claims))
    m[2].metric("Red flags", len(a.findings))
    m[3].metric("Serious", sum(f.severity == "high" for f in a.findings))

    unchecked = uploads.unreadable_checks(folder(S.version), a.files) if is_upload() else []
    if unchecked:
        st.info("**Not checked**, because a spreadsheet isn't in the layout the Analyst reads:\n"
                + "\n".join(f"- {u}" for u in unchecked))
    if not a.findings:
        st.success("No red flags: every claim checked is backed by the documents.")
    for f in a.findings:
        st.markdown(ui.finding_card(f, advice_for(f.flaw_id)), unsafe_allow_html=True)

    with st.expander(f"Red flags the AI suggested but couldn't prove, so they're hidden ({len(a.dropped)})"):
        if a.dropped:
            for f, why in a.dropped:
                st.markdown(f"- **{escape(f.title)}**: {escape(why)}")
        else:
            st.write("None: every red flag quoted text that exists on its page.")
    with st.expander("Every number and claim the Analyst checked"):
        for c in a.claims:
            st.markdown(f"- `{c.metric}` **{escape(c.value)}** · {c.doc} {c.ref}: “{escape(c.quote)}”")

    b, n = st.columns([1, 5])
    with b:
        back_button()
    with n:
        if st.button("Next: the Associate's questions →", type="primary"):
            go(2)

# ---------------------------------------------------------------------------
# 2. Associate
# ---------------------------------------------------------------------------
elif S.step == 2:
    a = S.analyst
    if not S.transcript:
        S.transcript = [first_question(a.findings)]
    st.markdown("## 2 · The Associate's room")
    st.markdown(f'<div class="pc-intro"><b>What this room checks:</b> can the founder answer the hardest '
                f'questions with evidence? An associate at the {escape(inv.name)} asks one question at a '
                f'time, starting from the Analyst\'s red flags and the fund\'s priorities. '
                f'You answer as the founder.</div>', unsafe_allow_html=True)
    show_grades = st.toggle("Show how each answer landed", value=True)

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
                        S.investor_id, a.findings, S.transcript, text, startup=S.startup)
        if nxt is None:
            S.interview_over = True

    if not S.interview_over:
        given = [t.text for t in S.transcript if t.role == "founder"]
        c1, c2, c3 = st.columns(3)
        if not is_upload():  # recorded founder answers exist for the TerraVolt example only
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
        if not interactive():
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
                            S.voice_text = (voice.transcribe(data, voice.generic_vocabulary(S.startup))
                                            if is_upload() else voice.transcribe(data))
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
                st.caption(f"Spoken and typed answers are answered live: turn off **{REPLAY_TOGGLE}** first.")
        typed = st.chat_input("Answer as the founder…") if interactive() else None
        if typed:
            answer(typed)
            st.rerun()
    else:
        st.success("Interview complete. The Partner now takes the case to the investment committee.")
    b, n = st.columns([1, 5])
    with b:
        back_button()
    with n:
        if S.interview_over and st.button("Next: the Partner & Committee's decision →", type="primary"):
            go(3)

# ---------------------------------------------------------------------------
# 3. Partner
# ---------------------------------------------------------------------------
elif S.step == 3:
    a = S.analyst
    if S.partner is None:
        S.partner = llm_guard("The Partner is writing the investment committee memo…", run_partner,
                              S.investor_id, a.files, a.findings, S.transcript, startup=S.startup)
    key = run_key(S.version, S.investor_id)
    if key not in S.runs:
        # built from plain dicts so it survives Streamlit reloading the pitchence modules
        S.runs[key] = RunResult.model_validate({
            "version": S.version, "investor_id": S.investor_id,
            "folder": str(folder(S.version)), "analyst": a.model_dump(),
            "transcript": [t.model_dump() for t in S.transcript], "partner": S.partner.model_dump()})
        S.scroll_top = True  # this rerun can cut off the first render's scroll, so scroll again
        st.rerun()  # redraw the stepper above, so Before / After unlocks as soon as both runs exist
    p = S.partner
    label = VERDICT_LABELS.get(p.verdict or "", "-")

    st.markdown("## 3 · The Partner & Committee's room")
    st.markdown(f'<div class="pc-intro"><b>What this room decides:</b> does the case fit the '
                f'{escape(inv.name)}? The Partner writes the memo for the investment committee, and the '
                f'case is scored on the fund\'s own criteria.</div>', unsafe_allow_html=True)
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
            f'<h2 style="margin:.2rem 0">{escape(S.startup)}'
            f'{"" if is_upload() else " <span style=\"font-weight:400\">· fictional startup</span>"}</h2>'
            f'<div>{ui.pill(label, ui.TEAL if p.verdict == "Invest" else ui.AMBER if p.verdict == "Hold" else ui.RED)}'
            f' <span class="pc-note">Data room {VERSION_LABEL[S.version].lower()}</span></div>'
            f'<h3>Investment thesis alignment</h3><div>{escape(p.thesis_alignment)}</div>'
            f'<h3>Strengths</h3>{bullets(p.strengths)}'
            f'<h3>Principal concerns</h3>{bullets(p.principal_concerns)}'
            f'<h3>Conditions for reconsideration</h3>{conditions}'
            f'<div class="pc-footer">{escape(ui.MEMO_FOOTER)}</div></div>', unsafe_allow_html=True)

    st.markdown(f"### How the score was built: the {escape(inv.name)}'s criteria")
    st.markdown(ui.rubric_table(p.criteria), unsafe_allow_html=True)
    st.write("")

    if S.version == "v1":
        st.info("Fix what the Analyst and the Associate found, then upload the fixed data room: every room "
                "runs again with the same investor and criteria, so you can see what changed."
                if is_upload() else
                "The founder fixed what the Analyst found. Run the same rooms again on the fixed data room, "
                "with the same investor and the same criteria, and see what changes.")
    b, n = st.columns([1, 5])
    with b:
        back_button()
    with n:
        if S.version == "v1" and is_upload():
            if st.button("Next: upload the fixed version →", type="primary"):
                S.await_fixed = True
                go(0)
        elif S.version == "v1":
            if st.button("Next: re-run with the fixes →", type="primary"):
                S.version = "v2"
                reset_rooms()
                go(1)
        elif both_runs and st.button("Next: see the before and after →", type="primary"):
            go(4)
        elif not both_runs:
            st.caption("To compare, go back to Start and run the data room before fixes with this investor.")

# ---------------------------------------------------------------------------
# 4. Before / After
# ---------------------------------------------------------------------------
elif S.step == 4:
    r1, r2 = S.runs.get(run_key("v1", S.investor_id)), S.runs.get(run_key("v2", S.investor_id))
    if not (r1 and r2):
        st.info("Run both data rooms with this investor first.")
        st.stop()
    # rebuilt from plain dicts, like the stored runs: survives Streamlit reloading the pitchence modules
    c = compare(*(RunResult.model_validate(r.model_dump()) for r in (r1, r2)))

    st.markdown("## Before and after the fixes")
    st.markdown(f'<div class="pc-intro">Same startup, same investor ({escape(inv.name)}), same criteria. '
                f'Only the data room changed.</div>', unsafe_allow_html=True)
    g1, mid, g2 = st.columns([2, 1, 2])
    with g1:
        st.markdown('<div style="text-align:center" class="pc-label">Before fixes</div>', unsafe_allow_html=True)
        st.markdown(ui.gauge(c.score_before, c.verdict_label_before), unsafe_allow_html=True)
    with mid:
        st.markdown(f'<div style="text-align:center;margin-top:3.2rem;font-size:2.3rem;font-weight:700;'
                    f'color:{ui.TEAL}">+{c.score_after - c.score_before:g}</div>'
                    f'<div style="text-align:center" class="pc-note">points</div>', unsafe_allow_html=True)
    with g2:
        st.markdown('<div style="text-align:center" class="pc-label">After fixes</div>', unsafe_allow_html=True)
        st.markdown(ui.gauge(c.score_after, c.verdict_label_after), unsafe_allow_html=True)

    st.markdown("### Criterion by criterion")
    st.markdown(ui.delta_table(c.criteria), unsafe_allow_html=True)

    if c.answer:
        st.markdown("### The same question, answered again")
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
