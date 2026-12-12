# Behavioral AI

How MaxTotalSec scores events and writes incident summaries. The exact input format the AI expects is in [AI_INPUT.md](AI_INPUT.md).

## Modules

The `ai/` package is plain Python with scikit-learn and has no dependency on the backend.

| Module | Purpose |
|---|---|
| `features.py` | Builds per-user baselines (usual hours, weekend activity, average download size, known devices, known countries) and turns each event into numeric features |
| `model.py` | Trains the Isolation Forest and exposes `train`, `score_event`, `analyze_event` |
| `rules.py` | Deterministic rules, with stateful memories for travel, downloads and honeypot activity |
| `explain.py` | Turns features and fired rules into readable reasons |
| `summarize.py` | LLM or template incident summaries |
| `synthetic.py` | Generates the training data: 20 users × 30 days of normal activity |
| `adapter.py` | Maps backend database rows to the AI's input format |

## Anomaly score

An Isolation Forest (100 trees, `random_state=42`) is trained only on normal behavior. Raw scores are calibrated so that typical events land between 0 and 30, and rarer ones climb toward 100.

## Rules

Rules set a minimum score for patterns that are always dangerous:

| Rule | Condition | Min. score |
|---|---|---|
| Honeytoken | `event_type == honeytoken_access` or `details.honeytoken == true` | 100 |
| Active honeypot attacker | 3+ honeypot actions from the same IP within 10 min | 95 |
| Cloned badge | `signature_valid == false` | 90 |
| Impossible travel | Distance > 100 km and speed > 900 km/h since the user's last location (haversine) | 85 |
| Honeypot contact | Any interaction with a decoy service | 80 |
| Download volume | ≥ 5× the user's average download | 80 |
| Shadow AI | Upload to an AI domain within 1 h of a download ≥ 3× average | 75 |
| New country | Country not in the user's baseline | 70 |
| New device | Device not in the user's baseline | 60 |

## Final score

**Final score = `max(rule_score, anomaly_score)`.** Personal rules (travel, downloads, country, device, hours) apply only to users. Non-user entities such as attacker IPs get only the entity-independent rules (honeypot, honeytoken, cloned badge).

## Stateful memories

Impossible travel, shadow AI and honeypot activity need history. Each memory is saved atomically to a small JSON file under `models/`, so it survives a restart. That's why the worker must run as a single process.

## Retraining

`POST /api/v1/risk/retrain` retrains the model on the synthetic history plus every live event that scored below amber (< 50). The model learns new normal behavior without learning from attacks.

## LLM incident summaries

`POST /api/v1/ai/summarize/{incident_id}` returns an advisory summary of an incident: what happened, why it matters, and suggested next steps.

- If `ANTHROPIC_API_KEY` is set, Claude writes the summary. If not, an offline template does, with the same structure.
- **Prompt-injection safeguards:**
  - Event content is passed as quoted, shortened, untrusted data, and the model is told never to follow instructions inside it.
  - Text that addresses an AI ("ignore previous instructions" and similar) is detected and listed first as a likely injection attempt.
  - The risk level and the incident type are set by code, never by the model.
  - If the model calls a red or amber incident "safe" or a "false positive", its answer is discarded and the template is used.
  - The LLM can't trigger actions, and every call is logged.

---

[← Back to README](../README.md)
