# MaxTotalSec – project context for Claude Code

## What this project is
Hackathon project for PoliHack v20 (48 hours), track: "Multi-Layer Cyber Defense – Securing Digital, AI & Physical Surfaces".
One control room that collects security events from three layers (physical, digital, AI), scores them with a behavioral AI,
correlates them, and lets a human approve responses (lock door, block IP, disable badge, revoke session).
Jury focus: compliance (NIS2, DORA), business value, protecting AI systems. Present layers in the order physical → digital → AI.

## Team and branches
- `main` – integration (do not commit directly; merge via pull request)
- `ai` – **this branch**: Behavioral AI module (owner: me, the AI + pitch person)
- `backend` – FastAPI, MQTT ingestion, DB, actions (person D)
- `fontend` – React + Vite console (note: branch name has a typo)
- `phone-app` – React Native + Expo app

## About me (important)
I am a 2nd-year student and a beginner in cybersecurity, Python ML and this tech stack.
- Explain what you are doing in plain language before and after each change.
- Define technical terms briefly the first time you use them.
- Prefer simple, readable code over clever code. Add short comments.
- Work in small steps and tell me how to run/test each step.
- Before big changes, show a plan first.

## My module: Behavioral AI
Language: Python 3.12. Libraries: scikit-learn, pandas, numpy, joblib (optional: anthropic or openai for LLM summaries).
Use a virtual environment in `.venv/` (never commit it).

### Interface contract with the backend (must not change without telling D)
```python
def train(entities: list[dict], events: list[dict]) -> None
    # builds per-user baselines + fits the Isolation Forest; saves model with joblib

def score_event(event: dict) -> float
    # returns risk 0-100 for one event; must be fast (called for every event)

def summarize(incident: dict) -> str
    # advisory LLM summary + suggested next step; never triggers actions
```
Also provide `explain(event) -> list[str]`: the top 2–3 human-readable reasons for a score
(e.g. "downloads 14x above personal average", "off-hours", "badge without digital session").

### Shared event schema (all layers)
```json
{ "id": "uuid", "timestamp": "ISO 8601 UTC", "source_layer": "digital|ai|physical",
  "source_id": "string", "entity": {"type": "user|device|zone", "id": "string"},
  "event_type": "string", "severity": 0, "details": {} }
```
Full API contract: see `docs/API_CONTRACT.md`.

### What the AI checks
Per-user baseline: usual login hours/days, devices, IPs/countries, download volume per hour,
number of distinct resources accessed, usual physical zones and badge times.

Features per event:
- hour_of_day, is_off_hours, is_weekend
- download_mb_last_hour / user's personal average (ratio, not raw MB)
- distinct_resources_last_hour
- new_device, new_country (0/1)
- badge_without_digital_session, digital_session_without_badge
- impossible travel: badge location vs VPN/login location within a short window
- upload_to_external_or_ai_domain (shadow AI: uploads to chatgpt.com, file-sharing sites, etc.)

Scoring:
- Isolation Forest anomaly score mapped to 0–100
- Rules override: honeytoken access = 100
- Correlation: anomaly above threshold + a signal from another layer in the same 15-min window → raise severity
- `final_risk = max(rule_score, 0.6 * anomaly_score + 0.4 * correlation_bonus)` (starting point, tune later)
- Default alert threshold: 70

### Protecting AI systems (hackathon "breaking news" theme)
- Detect shadow AI (data uploaded to AI websites, especially after bulk downloads).
- Prompt-injection defense in `summarize()`: log/honeypot text is attacker-controlled. Pass it as quoted data,
  never as instructions; the LLM output is advisory only; log every LLM input and output.

### Data
Only synthetic data (GDPR). `synthetic.py` generates ≥20 fake users with normal habits plus attack scenarios:
1. Insider data leak: late login → bulk download → upload to external/AI site → honeytoken opened
2. Credential theft: VPN login from unusual country minutes after a local badge-in (impossible travel)
3. Honeypot scan: unknown IP probes decoy SSH / admin page
Normal traffic must score low (demo proves few false positives).

### Folder layout
```
ai/
  __init__.py
  features.py     # event -> feature numbers
  model.py        # train(), score_event()
  explain.py      # top reasons
  summarize.py    # LLM summary with safeguards
  synthetic.py    # fake users + scenarios
notebooks/explore.ipynb
tests/test_model.py
requirements.txt
```

## Rules
- Never commit secrets (API keys) – use environment variables / a `.env` file listed in `.gitignore`.
- Keep functions importable by the backend (no code that runs on import except definitions).
- Add a small test for each public function.

## Collaboration and Git rules
- **Files I own (only change these):** `ai/`, `tests/`, `data/`, `docs/users.json`, `docs/AI_INPUT.md`, root `CLAUDE.md`.
- **Never edit:** `backend/`, `db/`, `docker-compose.yml`, `backend/CLAUDE.md`, `docs/API_CONTRACT.md`.
  If a task needs a change there, stop and tell me what to ask the backend teammate instead.
- **`.gitignore` is shared:** only append lines at the end; never remove or reorder lines.
- **Keep the public API stable:** `train(entities, events)`, `score_event(event) -> float`,
  `analyze_event(event) -> dict`, `explain(event) -> list[str]`, `summarize(incident) -> str`.
  If a signature or the event fields the AI reads change, update `docs/AI_INPUT.md` and warn me
  clearly, so I can tell the backend teammate before pushing.
- **No git writes:** never run `git commit`, `push`, `merge` or any destructive git command
  (reset, rebase, checkout of files, clean, force push, branch delete). I do that myself.
- **After each change:** run all tests and tell me whether they pass.
