# AGENTS.md

## Project overview
This repository is a Python project for **Chai Corner Café** that implements the customer refund decision process defined in `Cafe refund SOP.pdf`.

**Source of truth:** `Cafe refund SOP.pdf` (Chai Corner Café — Standard Operating Procedure: Customer Refunds). When code and this document disagree, follow the SOP and update this file only if the SOP changes.

## Domain rules (from SOP)

### Refund eligibility rules
1. A refund is allowed only within **7 days** of purchase.
2. The customer must show the **bill**.
3. Food or drink that has been **opened** gets **no refund**.
4. Refunds above **₹1500** need **manager approval**.

### Decision logic
Evaluate in this order:
- If **any** of rules 1–3 fails: **Reject**.
- If rules 1–3 pass and the amount is **above ₹1500**: **Ask manager**.
- Otherwise: **Approve**.

### Payout rule
Refunds are paid back the **same way the customer paid** (`cash` or `UPI`).

## Working conventions for agents

### General
- Keep changes small, readable, and consistent with existing code.
- Do not invent business rules beyond the SOP. If a case is ambiguous, surface it explicitly (e.g., return/raise a clear validation result) rather than guessing.
- Preserve the SOP decision order and wording semantics (Reject / Ask manager / Approve).

### Python guidelines
- Target **Python 3.11+** (matches the local environment).
- Use clear, typed interfaces for refund inputs/outputs (e.g., `dataclasses` or Pydantic models where appropriate).
- Keep core decision logic pure and testable (no I/O inside the decision function).
- Prefer explicit enums/constants for outcomes and payment methods (`APPROVE`, `REJECT`, `ASK_MANAGER`; `CASH`, `UPI`).
- Handle currency/amounts carefully; treat the ₹1500 threshold as **strictly greater than 1500** per the SOP.

### Suggested structure (create as needed)
```
.
├── AGENTS.md
├── Cafe refund SOP.pdf
├── README.md
├── pyproject.toml
├── src/
│   └── refund_checker/
│       ├── __init__.py
│       ├── models.py        # inputs/outputs, enums
│       ├── rules.py         # SOP rule checks
│       └── decision.py      # decision orchestration
└── tests/
    ├── test_rules.py
    └── test_decision.py
```
Adapt to the existing layout if the project already has one; do not reorganize without reason.

## Testing
- Add/maintain unit tests for every SOP rule and the combined decision logic.
- Minimum cases to cover:
  - purchase > 7 days old → Reject
  - missing bill → Reject
  - opened item → Reject
  - valid, amount <= 1500 → Approve
  - valid, amount == 1500 → Approve (not above threshold)
  - valid, amount > 1500 → Ask manager
  - payout method preserved as cash/UPI
- Prefer `pytest`. Run tests with:
  ```bash
  python -m pytest -q
  ```

## Running / developing
- Install (when a package is defined):
  ```bash
  python -m pip install -e ".[dev]"
  ```
- Keep dependencies minimal; standard library is sufficient for the core decision logic.

## Notes / assumptions to confirm
- "Within 7 days of purchase" — confirm whether the 7th day is inclusive (implementation should make this explicit and be easy to adjust).
- Amount currency is INR (₹) as shown in the SOP.
- The SOP lists only cash/UPI payouts; validate inputs accordingly and report unsupported methods clearly.
