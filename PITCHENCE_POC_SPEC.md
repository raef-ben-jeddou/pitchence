# Pitchence PoC: Build Spec

Hackathon: AI Impact Challenge 3.0 (American Corner Sousse). Demo on **6 December 2026**. Team: Raef and Hela.
Goal: build a working web prototype by tonight. Reliability matters more than breadth.

---

## 1. What Pitchence is

Pitchence is a stress test of the investment case for **deep-tech founders in Tunisia and North Africa** at pre-seed or seed.
It lets founders practise being *evaluated as an investment*, not just practise pitching.

Positioning: **"Stress-test your startup before investors do."**

The two things the jury must remember:
1. **It catches the technical claims your evidence doesn't support** (for example TRL 7 claimed when the evidence shows lab only).
2. **It shows measurable improvement** after the founder fixes them: same rubric, re-scored, with a before and after.

Every output is labelled **"Simulated, not a real investment recommendation."**

---

## 2. Demo flow (what the app must do)

| Step | Room | Behaviour | What the screen shows |
|---|---|---|---|
| 0 | Setup | Load the demo data room (v1) or upload files. Pick an investor archetype (3 options). | File list, investor cards |
| 1 | **Analyst** | Pulls claims and numbers from every file with doc and page refs, cross-checks them with Python rules, and checks that required documents are present | **Finding cards**: severity, title, why it matters, required fix, and source quotes with doc and page for *both sides* of each contradiction |
| 2 | **Associate** | Builds questions from the findings and the investor thesis (RAG), one at a time, adapting its follow-ups to the founder's answers (about 4 to 6 turns) | Chat. Text by default, plus an optional mic button (Whisper speech to text) |
| 3 | **Partner** | Reads the findings, the Q&A transcript and the rubric | **Investment committee memo**: verdict (Pass / Hold / Invest), thesis alignment, strengths, principal concerns, conditions for reconsideration. **Rubric table** (red, amber or green per criterion with a one-line reason), **score /100** |
| 4 | **Fix and re-run** | Load data room v2 and re-answer one question live (the TRL question). Re-run all rooms with the **same rubric**. | **Before and after**: v1 vs v2 score, each criterion's change, the original weakness, how the AI found it, what the founder changed, why the new version holds up better |

Success criterion: the Analyst finds **all 5 flaws in v1** and **none of them in v2**, and the score rises for reasons the jury can follow.

---

## 3. Fictional startup and data room

Startup: **TerraVolt**, a fictional Tunisian green deep-tech startup (perovskite-silicon tandem solar modules for industrial rooftops). It is raising pre-seed or seed.

Generate the data room with a script (`data/generate_dataroom.py`, using reportlab for PDFs and openpyxl for xlsx) so the content is controlled and can be reproduced.

### v1 files and the 5 planted flaws

| File | Content |
|---|---|
| `deck_v1.pdf` (about 10 pages) | Problem, solution, tech, traction, market, business model, team, the ask |
| `financials_v1.xlsx` | P&L 2024 to 2027, revenue lines, headcount |
| `tech_report_v1.pdf` (about 4 pages) | Lab test results and test conditions |
| `use_of_funds_v1.xlsx` | Breakdown of the raise |
| *(no cap table)* | |

| # | Flaw | Where it is planted |
|---|---|---|
| 1 | **TRL mismatch** | Deck p.4 says "TRL 7, ready for industrial deployment". Tech report p.2 shows lab-scale validation only (about TRL 4 to 5), with no field data. |
| 2 | **Unsupported performance claim** | Deck p.3 says "30% more power from the same roof". The tech report has no test data supporting 30% (it shows about 18% on lab cells under standard test conditions). |
| 3 | **Revenue mismatch** | Deck p.6 gives €120k revenue for 2025. Financials row 12 gives €80k for 2025. |
| 4 | **Raise vs use of funds** | Deck p.10 asks for €800k. The use-of-funds table sums to €550k. |
| 5 | **Missing document** | No cap table in the data room. |

### v2 (corrected)
- The deck says "TRL 5 lab-validated; next milestone: 6-month industrial pilot with 2 prospective customers".
- The performance claim is revised to the measured 18%, with a reference to the tech report table.
- Revenue is €80k everywhere.
- Use of funds sums to €800k, with each line tied to a milestone.
- `cap_table_v2.xlsx` is added.

### Demo answer pair (for the live re-answer)
- v1 answer: "Our technology has been validated and is ready for industrial deployment."
- v2 answer: "We have completed laboratory validation and reached TRL 5. Our next milestone is a six-month industrial pilot with two prospective customers to validate reliability and operating economics before commercial deployment."

---

## 4. Investor archetypes (built from typical public theses, no real fund named)

Store each one as `investors/<id>/profile.md` (thesis, ticket, stage, geography, what they look for, red flags) plus `rubric.json`. Chunk the profile.md text into Chroma for the Associate's RAG.

### A. EU climate deep-tech fund (`eu_climate_fund`)
Ticket €300k to €1M, pre-seed or seed, climate and energy deep tech, Europe and MENA.
Looks for: IP, a credible TRL path, paying pilots, a strong team. Red flags: overstated TRL, no paying pilot, a raise that doesn't match its milestones.

| Criterion | Weight |
|---|---|
| Technology readiness backed by evidence | 25 |
| Technical claims backed by data | 15 |
| Commercial validation | 15 |
| Financial consistency | 15 |
| Raise linked to milestones | 15 |
| Market and thesis fit | 10 |
| Data room completeness | 5 |

### B. Tunisian innovation grant jury (`tn_grant_jury`)
Non-dilutive grant of up to about 150k TND. Looks for innovation, local jobs and impact, feasibility, a consistent budget.
Red flags: an inconsistent budget, unrealistic timelines, no local impact.

| Criterion | Weight |
|---|---|
| Innovation and technical feasibility | 25 |
| Local impact (jobs, Tunisian value chain) | 20 |
| Budget consistency | 20 |
| Realistic work plan and milestones | 15 |
| Team capacity | 10 |
| Documentation completeness | 10 |

### C. Business angel (`angel`)
Ticket €25k to €100k. Looks for the team, early traction, clarity and a realistic ask. Red flags: numbers that don't match, claims the founder can't explain simply.

| Criterion | Weight |
|---|---|
| Team and founder credibility | 25 |
| Clarity of the story | 20 |
| Traction evidence | 20 |
| Consistency of the numbers | 20 |
| Size and use of the ask | 15 |

**Scoring is deterministic:** green = 100%, amber = 50%, red = 0% of each weight, then summed out of 100.
The LLM picks green, amber or red for each criterion with a reason that cites findings or answers. Python computes the score. The verdict comes from thresholds (under 50 Pass, 50 to 74 Hold, 75 and above Invest) and is overridden to Hold if any criterion with weight of at least 15 is red.

---

## 5. Architecture

- **One Streamlit app** in Python, with each room as a page or step. **No separate backend.**
- **LLM:** Anthropic API. The model is set in `.env` (`PITCHENCE_MODEL`, default `claude-sonnet-5-5`). All agent outputs are JSON validated with pydantic.
- **Parsing:** PyMuPDF for PDFs (text per page), pandas and openpyxl for xlsx (cell and row refs).
- **Analyst pipeline:** LLM claim extraction (claim, value, unit, doc, page or row, quote) → **Python rules** (numeric cross-checks across docs, sum checks, required-document checklist) → LLM for semantic checks (claim vs evidence, such as TRL or performance) → **grounding validator**.
- **Grounding validator (mandatory):** a finding is dropped unless each quote it cites actually appears in the parsed text of the cited doc and page. The rule is "no source, no warning".
- **Associate:** Chroma, using local embeddings (sentence-transformers `all-MiniLM-L6-v2`), retrieves the top-k chunks of the chosen investor's profile into the persona prompt, together with the findings and the conversation so far.
- **Shared memory:** a single `Session` object (files, findings, transcript, rubric results), passed between the rooms.
- **Voice (optional):** a mic button using Whisper. It falls back to text if it isn't available.
- **Fallback cache:** `cache/<dataroom_version>/<investor_id>/<room>.json`. A sidebar toggle "Use cached results" lets the app replay instantly without network. Add a script `scripts/warm_cache.py` that runs every combination of investor and data room version.
- **Secrets:** `ANTHROPIC_API_KEY` goes in `.env`. Provide a `.env.example` and keep `.env` in `.gitignore`.

### Suggested layout
```
pitchence-poc/
  app.py
  pitchence/  (parsing.py, analyst.py, rules.py, grounding.py, associate.py, partner.py, scoring.py, rag.py, cache.py, models.py, llm.py)
  prompts/    (analyst_extract.md, analyst_semantic.md, associate.md, partner.md)
  investors/  (eu_climate_fund/, tn_grant_jury/, angel/)
  data/       (generate_dataroom.py, v1/, v2/)
  cache/
  scripts/warm_cache.py
  tests/test_flaws.py   # asserts 5/5 flaws in v1, 0 of them in v2
  requirements.txt, .env.example, README.md
```

---

## 6. Build order (each step should be runnable before moving on)

1. Generate the data room for v1 and v2, then check the planted flaws by reading them back.
2. Parsing, then the Analyst (extraction, rules, semantic checks, grounding). `tests/test_flaws.py` must pass: 5/5 on v1 and 0/5 on v2.
3. Investor profiles, rubrics, RAG and the Associate chat.
4. Partner memo, deterministic scoring and verdict.
5. Before and after comparison screen.
6. Streamlit UI polish: a clean dark or neutral theme, finding cards, a rubric table, a score gauge, the "Simulated" banner.
7. Fallback cache and the `warm_cache.py` script.
8. Optional: voice input.

## 7. Not in scope today
User accounts, a database, real fund names, deck generation, a pitch-delivery analysis room, deployment beyond running locally (or Streamlit Community Cloud if there's time).

## 8. UI copy rules
Plain English. Every finding card shows: **severity** · **title** · **why it matters** · **required action** · **evidence** (quote, doc, page). The memo footer reads "Illustrative simulated output, not a real investment recommendation or commitment."

---

## 9. Brand and visual identity

Source: `assets/pitchence_brand_sheet.jpg`. It contains the wordmark in light and dark versions plus the app icon. The wordmark is lowercase "pitchence". The **"n" is drawn as an arch with an open door**, the brand symbol for "the room you walk into before the real one".

### Palette (sampled from the logo)
| Token | Hex | Use |
|---|---|---|
| `navy` | `#13213C` | Primary text, dark backgrounds, sidebar, headers |
| `cream` | `#F6F5F0` | Main app background, text on navy |
| `teal` | `#1D786F` | Primary accent: buttons, active room, links, **green rubric status** |
| `amber` | `#F0A740` | Highlight: the i-dot, the score, key call-outs, **amber rubric status** |
| `peach` | `#FDE2AB` | Soft fills: card backgrounds for highlights, the "after" side of before and after |
| `red` (functional, not in the logo) | `#C2473A` | **Red rubric status** and high-severity findings only |

Rules: cream background with navy text by default. Teal and amber are accents and should not cover large areas. Keep red for problems so it stays meaningful. Text on teal or navy is cream.

### Logo use
- The demo session should crop or recreate the wordmark as a transparent PNG or SVG (`assets/logo_light.png` for cream backgrounds, `assets/logo_dark.png` for navy) and the icon (`assets/icon.png`). Do not redraw or alter the letterforms. If a clean crop isn't possible, ask Raef for the original files.
- Use the wordmark at the top of the sidebar and the icon as the Streamlit `page_icon`.

### Typography and UI
- The wordmark is a geometric sans. For UI text use **Sora** or **Manrope** (Google Fonts), and fall back to the system sans.
- Streamlit theme in `.streamlit/config.toml`: `primaryColor="#1D786F"`, `backgroundColor="#F6F5F0"`, `secondaryBackgroundColor="#FFFFFF"`, `textColor="#13213C"`, `font="sans serif"`, plus custom CSS for cards, rounded corners (about 12px) and the navy sidebar.
- **Rooms as doors:** show the room stepper (Analyst → Associate → Partner) as three small arch or door icons echoing the "n". The current room is teal and done rooms are filled with amber.
- The score gauge uses amber for the number and teal, amber or red bands by verdict.
