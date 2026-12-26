# UniDesign — Human Factors and Adaptive Interaction Research

**Research snapshot:** 2026-12-21  
**Status:** Initial evidence review; design principles are hypotheses pending user studies.

## Executive finding

Adaptive intelligence is not automatically good UX. The system's ability to act must be balanced against the user's ability to understand, predict, interrupt, override and recover. UniDesign should optimize for **appropriate assistance and retained agency**, not maximum automation or maximum interface change.

The evidence reviewed supports a mixed-initiative direction: automation and user control should be tunable, interaction strategies should be communicated clearly, and users should be able to appropriate the system through learnable controls. This is a stronger foundation than a simplistic rule such as "higher confidence means more autonomy."

## 1. Evidence reviewed

### Preemptive, Buffered, or Guided? Empirical Studies on Human–AI Interaction Strategies for Software Test Case Development
- ACM DOI: https://dl.acm.org/doi/10.1145/3817601
- The study compares human–AI interaction strategies and concludes with recommendations for mixed-initiative designs that balance automation and user control, communicate the strategy clearly, and support user appropriation through learnable guided prompts.
- Relevance: UniDesign should expose meaningful assistance modes and explain how the system will participate, rather than silently changing the interaction contract.

### Adaptive automation: Status of research and future challenges (2024)
- Search entry / bibliographic discovery: https://www.google.com/search?q=%22Adaptive+automation%3A+Status+of+research+and+future+challenges%22
- The review frames adaptive automation as dynamic allocation of functions based on system conditions, performance and human attributes. This points to a socio-technical control problem, not merely a layout optimization problem.
- Limitation: the current source discovery was a search result, not a full-text appraisal. Treat this as a lead for deeper review, not as decisive evidence.

### Effects of Timing on Users' Agency during Mixed-Initiative Interaction (2017)
- Bibliographic discovery: https://scholar.google.com/scholar?q=%22Effects+of+Timing+on+Users%27+Agency+during+Mixed-Initiative+Interaction%22
- The title and indexed record identify timing as a factor in user agency during mixed-initiative interaction.
- Limitation: full paper and exact effect sizes have not yet been reviewed. Do not infer a quantitative design rule from the title alone.

## 2. Design implications for UniDesign

These are proposed requirements to validate, not universal laws.

1. **Assistance mode must be legible.** Users should know whether the system is observing, recommending, rearranging or preparing an action.
2. **Autonomy must be adjustable.** Provide a stable/manual baseline and an understandable way to reduce or disable adaptation.
3. **Interruption must be safe.** Users can stop, defer or dismiss a proposal without losing task progress.
4. **Timing is part of the interaction.** Avoid interrupting high-focus or high-risk workflows merely because a model has a suggestion. Prefer user-invoked assistance or low-disruption moments unless urgency is real.
5. **No confidence-only escalation.** Confidence is one input; consequence severity, reversibility, user preference, context reliability and task phase also matter.
6. **Preserve a stable mental model.** Keep navigation, object identity, critical controls and workflow state stable unless the user explicitly requests a larger reconfiguration.
7. **Make reversibility real.** A visible undo/revert path must restore the previous experience state, not merely hide the latest suggestion.
8. **Separate suggestion from execution.** Preparing a form or proposing a business action is not permission to submit, pay, delete, change access or commit a transaction.
9. **Support appropriation.** Learnable controls, explicit preferences and predictable defaults should let users shape the system over time.
10. **Measure agency as an outcome.** Track user understanding, ability to predict changes, interruption/rejection, reversals, recovery and task success—not just click-through or time saved.

## 3. Proposed adaptation risk model

| Risk class | Example | Default behaviour |
|---|---|---|
| R0 — Presentational | Highlight, reorder secondary information, expand a dismissible explanation | May apply automatically when confidence and accessibility checks pass |
| R1 — Workflow-affecting | Change workspace grouping, surface a different tool, alter density in an active task | Preview or user preference; preserve a stable alternative |
| R2 — Navigation / commitment preparation | Replace primary navigation, prefill a consequential form, stage a destructive action | Explicit confirmation before applying the experience change; no transaction execution |
| R3 — Consequential operation | Submit, pay, delete, change permissions, commit business records | Outside adaptive UI authority; separate application authorization and transaction flow |

This is a proposed policy taxonomy. It must be tested against actual product workflows and threat models.

## 4. Stability controller — candidate signals

The controller should consider:
- Context confidence and provenance.
- Consequence class and reversibility.
- Current task phase and interruption cost.
- User's explicit autonomy preference.
- Recent adaptation frequency and cooldown.
- Rejection, undo and rollback signals.
- Task success, errors and recovery.
- Accessibility and device constraints.

Do not infer user satisfaction from non-reversal alone. Users may fail to notice changes, may not know how to reverse them, or may tolerate unwanted changes.

## 5. Minimum user-study questions

For each adaptation prototype, test:
- Can users predict what will change before it happens?
- Can they explain why the change occurred?
- Can they stop or reverse it?
- Does it reduce task effort without increasing errors?
- Does it preserve a stable route to critical functions?
- Does it create interruption, surprise or loss of control?
- Do different autonomy settings produce meaningfully different, understandable behaviour?

Use representative workflows and participants, including people using assistive technologies. Accessibility co-design must involve users, not only automated audits.

## 6. Open research gaps

- Obtain and review full texts, methods, participant profiles and effect sizes for the cited HCI studies.
- Review classic levels-of-automation and function-allocation literature.
- Review automation surprise, mode error, interruption management and cognitive load in adaptive interfaces.
- Identify validated instruments for perceived agency, trust calibration, predictability and workload.
- Conduct co-design with disabled users and users of voice, keyboard, switch and screen-reader input.
- Define product-specific risk thresholds and adaptation budgets from baseline evidence.

## 7. Sources and limitations

- ACM paper: https://dl.acm.org/doi/10.1145/3817601
- Adaptive automation review discovery: https://www.google.com/search?q=%22Adaptive+automation%3A+Status+of+research+and+future+challenges%22
- Mixed-initiative timing paper discovery: https://scholar.google.com/scholar?q=%22Effects+of+Timing+on+Users%27+Agency+during+Mixed-Initiative+Interaction%22

This is an initial desk-research synthesis, not a systematic review. Search snippets and bibliographic records are not substitutes for full-text appraisal. No numeric autonomy thresholds are justified yet.
