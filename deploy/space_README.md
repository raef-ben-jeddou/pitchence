---
title: Pitchence
emoji: 🚪
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 8501
pinned: false
short_description: Stress-test a startup's investment case before investors do
---

# Pitchence (proof of concept)

Pitchence reads a startup's data room the way an investor would, questions the founder in a
simulated due-diligence meeting, and scores the investment case on the investor's own rubric.

Three rooms: the **Analyst** cross-checks every document (Python rules plus AI checks, and every
quote is verified on its page), the **Associate** interviews the founder, and the **Partner**
writes the investment committee memo. The score and verdict are computed in Python, not by the AI.

The demo startup, TerraVolt, is fictional. This public version replays recorded AI responses.

*Simulated output, not a real investment recommendation.*
