"""Chai Corner Cafe - Refund eligibility checker.

Implements the customer refund decision process defined in "Cafe refund SOP.pdf".
Source of truth: Cafe refund SOP.pdf (Standard Operating Procedure: Customer Refunds).

Usage:
    python refund.py
    python refund.py --decide --days 3 --bill yes --opened no --amount 500 --payment upi
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Decision(str, Enum):
    """Refund decision outcomes (wording per SOP)."""

    APPROVE = "Approve"
    REJECT = "Reject"
    ASK_MANAGER = "Ask manager"


class PaymentMethod(str, Enum):
    """Supported original/payout payment methods (per SOP: cash or UPI)."""

    CASH = "cash"
    UPI = "upi"


# SOP rule 1: "A refund is allowed only within 7 days of purchase."
# Interpreted as days_since_purchase <= REFUND_WINDOW_DAYS (inclusive).
REFUND_WINDOW_DAYS = 7

# SOP rule 4: "Refunds above ₹1500 need manager approval."
# Strictly greater than this threshold requires manager approval.
MANAGER_APPROVAL_THRESHOLD_INR = 1500


@dataclass(frozen=True)
class RefundResult:
    """Outcome of a refund eligibility evaluation."""

    decision: Decision
    reason: str
    payout_method: PaymentMethod | None = None


def evaluate_refund(
    *,
    days_since_purchase: int,
    has_bill: bool,
    is_opened: bool,
    amount_inr: float,
    payment_method: PaymentMethod,
) -> RefundResult:
    """Evaluate refund eligibility using the SOP decision order.

    Decision order (SOP):
    - If any of rules 1-3 fails: Reject.
    - If rules 1-3 pass and the amount is above INR 1500: Ask manager.
    - Otherwise: Approve.

    Payout rule: refunds are paid back the same way the customer paid (cash/UPI).
    """
    if days_since_purchase < 0:
        raise ValueError("days_since_purchase cannot be negative")
    if amount_inr < 0:
        raise ValueError("amount_inr cannot be negative")

    # Rule 1: refund allowed only within 7 days of purchase.
    if days_since_purchase > REFUND_WINDOW_DAYS:
        return RefundResult(
            decision=Decision.REJECT,
            reason=(
                f"Purchase was {days_since_purchase} day(s) ago; refund is allowed only "
                f"within {REFUND_WINDOW_DAYS} days of purchase."
            ),
        )

    # Rule 2: customer must show the bill.
    if not has_bill:
        return RefundResult(
            decision=Decision.REJECT,
            reason="Customer must show the bill.",
        )

    # Rule 3: food or drink that has been opened gets no refund.
    if is_opened:
        return RefundResult(
            decision=Decision.REJECT,
            reason="Opened food or drink is not eligible for a refund.",
        )

    # Rules 1-3 passed. Apply rule 4 / final decision.
    if amount_inr > MANAGER_APPROVAL_THRESHOLD_INR:
        return RefundResult(
            decision=Decision.ASK_MANAGER,
            reason=(
                f"Amount INR {amount_inr:g} is above INR {MANAGER_APPROVAL_THRESHOLD_INR}; "
                "manager approval is required."
            ),
            payout_method=payment_method,
        )

    return RefundResult(
        decision=Decision.APPROVE,
        reason=f"All eligibility rules passed (amount INR {amount_inr:g}).",
        payout_method=payment_method,
    )


def ask_non_negative_int(prompt: str) -> int:
    """Prompt for a non-negative integer, re-asking on invalid input."""
    while True:
        raw = input(f"{prompt} ").strip()
        try:
            value = int(raw)
        except ValueError:
            print(color("Please enter a whole number (e.g., 0, 3, 7).", Ansi.RED))
            continue
        if value < 0:
            print(color("Please enter a non-negative number.", Ansi.RED))
            continue
        return value


def ask_yes_no(prompt: str) -> bool:
    """Prompt for a yes/no answer, re-asking on invalid input."""
    while True:
        raw = input(f"{prompt} (yes/no): ").strip().lower()
        if raw in {"y", "yes"}:
            return True
        if raw in {"n", "no"}:
            return False
        print(color("Please answer with 'yes' or 'no'.", Ansi.RED))


def ask_amount_inr(prompt: str) -> float:
    """Prompt for a non-negative INR amount, re-asking on invalid input."""
    while True:
        raw = input(f"{prompt} ").strip().replace(",", "").replace("₹", "").replace("INR", "").strip()
        try:
            amount = float(raw)
        except ValueError:
            print(color("Please enter a valid amount (e.g., 250 or 1499.50).", Ansi.RED))
            continue
        if amount < 0:
            print(color("Amount cannot be negative.", Ansi.RED))
            continue
        return amount


def ask_payment_method(prompt: str) -> PaymentMethod:
    """Prompt for a supported payment method (cash/UPI), re-asking on invalid input."""
    while True:
        raw = input(f"{prompt} (cash/upi): ").strip().lower()
        if raw == PaymentMethod.CASH.value:
            return PaymentMethod.CASH
        if raw == PaymentMethod.UPI.value:
            return PaymentMethod.UPI
        print(color("Please enter 'cash' or 'upi'.", Ansi.RED))


class Ansi:
    """Minimal ANSI color helpers for the plain-text fallback UI."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    CYAN = "\033[96m"
    YELLOW = "\033[93m"
    GREEN = "\033[92m"
    RED = "\033[91m"
    MAGENTA = "\033[95m"
    BLUE = "\033[94m"
    GRAY = "\033[90m"


def color(text: str, code: str) -> str:
    """Wrap text in an ANSI color code."""
    return f"{code}{text}{Ansi.RESET}"


def print_result(result: RefundResult) -> None:
    """Print the refund decision in a clear, colorful format."""
    decision_color = {
        Decision.APPROVE: Ansi.GREEN,
        Decision.REJECT: Ansi.RED,
        Decision.ASK_MANAGER: Ansi.YELLOW,
    }[result.decision]

    print()
    print(color("=" * 52, Ansi.MAGENTA))
    print(color(f"Decision: {result.decision.value.upper()}", Ansi.BOLD + decision_color))
    print(f"Reason: {result.reason}")
    if result.payout_method is not None:
        # SOP: "Refunds are paid back the same way the customer paid (cash or UPI)."
        print(
            color(
                f"Payout method: {result.payout_method.value.upper()} (same as original payment)",
                Ansi.GREEN,
            )
        )
    print(color("=" * 52, Ansi.MAGENTA))
    print()


def parse_bool_arg(value: str) -> bool:
    """Parse a yes/no CLI argument."""
    normalized = value.strip().lower()
    if normalized in {"y", "yes", "true", "1"}:
        return True
    if normalized in {"n", "no", "false", "0"}:
        return False
    raise argparse.ArgumentTypeError(f"expected yes/no, got {value!r}")


def parse_payment_method_arg(value: str) -> PaymentMethod:
    """Parse a cash/upi CLI argument."""
    normalized = value.strip().lower()
    try:
        return PaymentMethod(normalized)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected cash or upi, got {value!r}") from exc


def result_to_dict(result: RefundResult) -> dict[str, str | None]:
    """Serialize a refund result for machine-readable output."""
    return {
        "decision": result.decision.value,
        "reason": result.reason,
        "payout_method": result.payout_method.value if result.payout_method else None,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser."""
    parser = argparse.ArgumentParser(description="Chai Corner Cafe refund checker")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--decide",
        action="store_true",
        help="Evaluate a refund non-interactively and print JSON (used by the Ink UI).",
    )
    mode.add_argument(
        "--ui",
        action="store_true",
        help="Launch the React Ink interactive UI (requires Node.js + npm install).",
    )
    mode.add_argument(
        "--text",
        action="store_true",
        help="Use the built-in plain-text interactive prompt.",
    )
    parser.add_argument("--days", type=int, help="Days since purchase (non-negative integer).")
    parser.add_argument("--bill", type=parse_bool_arg, help="Whether the customer has the bill (yes/no).")
    parser.add_argument(
        "--opened",
        type=parse_bool_arg,
        help="Whether the food or drink was opened (yes/no).",
    )
    parser.add_argument("--amount", type=float, help="Refund amount in INR.")
    parser.add_argument(
        "--payment",
        type=parse_payment_method_arg,
        help="Original payment method (cash/upi).",
    )
    return parser


def run_decide_cli(args: argparse.Namespace) -> int:
    """Run non-interactive decision mode for programmatic callers (e.g. Ink UI).

    Supports partial evaluation so callers can ask questions one by one and stop
    early when the SOP already determines the outcome.

    Returns JSON:
    - {"status":"decision", "decision":..., "reason":..., "payout_method":...}
      when a final SOP decision is reached (including early reject).
    - {"status":"continue", "next":...} when rules evaluated so far pass and more
      input is needed.
    - {"status":"error", "error":...} on invalid input.
    """
    if args.days is None:
        print(json.dumps({"status": "error", "error": "Missing required argument for --decide.", "missing": ["--days"]}))
        return 2
    if args.days < 0:
        print(json.dumps({"status": "error", "error": "days_since_purchase cannot be negative"}))
        return 2

    # Rule 1
    if args.days > REFUND_WINDOW_DAYS:
        result = RefundResult(
            decision=Decision.REJECT,
            reason=(
                f"Purchase was {args.days} day(s) ago; refund is allowed only "
                f"within {REFUND_WINDOW_DAYS} days of purchase."
            ),
        )
        print(json.dumps({"status": "decision", **result_to_dict(result)}))
        return 0

    if args.bill is None:
        print(json.dumps({"status": "continue", "next": "bill"}))
        return 0

    # Rule 2
    if not args.bill:
        result = RefundResult(decision=Decision.REJECT, reason="Customer must show the bill.")
        print(json.dumps({"status": "decision", **result_to_dict(result)}))
        return 0

    if args.opened is None:
        print(json.dumps({"status": "continue", "next": "opened"}))
        return 0

    # Rule 3
    if args.opened:
        result = RefundResult(
            decision=Decision.REJECT,
            reason="Opened food or drink is not eligible for a refund.",
        )
        print(json.dumps({"status": "decision", **result_to_dict(result)}))
        return 0

    if args.amount is None:
        print(json.dumps({"status": "continue", "next": "amount"}))
        return 0
    if args.payment is None:
        print(json.dumps({"status": "continue", "next": "payment"}))
        return 0

    try:
        result = evaluate_refund(
            days_since_purchase=args.days,
            has_bill=args.bill,
            is_opened=args.opened,
            amount_inr=args.amount,
            payment_method=args.payment,
        )
    except ValueError as exc:
        print(json.dumps({"status": "error", "error": str(exc)}))
        return 2

    print(json.dumps({"status": "decision", **result_to_dict(result)}))
    return 0


COFFEE_LOGO = r"""
    (  )  (  )
     )(    )(
   .----------.
   |  ~~~~~~  |]
   \          /
    `--------'
"""


def main() -> None:
    """Run the interactive, one-question-at-a-time refund check."""
    print(color(COFFEE_LOGO, Ansi.YELLOW))
    print(color("  Chai Corner Cafe", Ansi.BOLD + Ansi.MAGENTA))
    print(color("  Refund Checker (Interactive SOP check)", Ansi.BOLD + Ansi.CYAN))
    print(color("  Source: Cafe refund SOP.pdf", Ansi.GRAY))
    print()
    print(color("Answer each question to determine refund eligibility.", Ansi.BLUE))
    print()

    # Rule 1: within 7 days of purchase.
    days_since_purchase = ask_non_negative_int(color("How many days ago was the purchase?", Ansi.CYAN))
    if days_since_purchase > REFUND_WINDOW_DAYS:
        print_result(
            RefundResult(
                decision=Decision.REJECT,
                reason=(
                    f"Purchase was {days_since_purchase} day(s) ago; refund is allowed only "
                    f"within {REFUND_WINDOW_DAYS} days of purchase."
                ),
            )
        )
        return

    # Rule 2: customer must show the bill.
    has_bill = ask_yes_no(color("Does the customer have the bill?", Ansi.CYAN))
    if not has_bill:
        print_result(
            RefundResult(
                decision=Decision.REJECT,
                reason="Customer must show the bill.",
            )
        )
        return

    # Rule 3: opened food/drink gets no refund.
    is_opened = ask_yes_no(color("Has the food or drink been opened?", Ansi.CYAN))
    if is_opened:
        print_result(
            RefundResult(
                decision=Decision.REJECT,
                reason="Opened food or drink is not eligible for a refund.",
            )
        )
        return

    # Rules 1-3 passed; collect remaining details for rule 4 / payout.
    amount_inr = ask_amount_inr(color("What is the refund amount (INR)?", Ansi.CYAN))
    payment_method = ask_payment_method(color("How did the customer pay?", Ansi.CYAN))

    result = evaluate_refund(
        days_since_purchase=days_since_purchase,
        has_bill=has_bill,
        is_opened=is_opened,
        amount_inr=amount_inr,
        payment_method=payment_method,
    )
    print_result(result)


def ui_available() -> bool:
    """Return True when the Ink UI appears to be installed locally."""
    project_dir = Path(__file__).resolve().parent
    return (project_dir / "node_modules").is_dir() and (project_dir / "package.json").is_file()


def run_ui() -> int:
    """Launch the React Ink UI, which calls back into this script for decisions."""
    project_dir = Path(__file__).resolve().parent
    package_json = project_dir / "package.json"
    if not package_json.is_file():
        print("Ink UI is not set up (missing package.json). Falling back to text mode.")
        main()
        return 0

    npx = shutil.which("npx")
    if npx is None:
        print("Node.js (npx) was not found on PATH, so the Ink UI cannot start.")
        print("Install Node.js, run `npm install` in this folder, then run `python refund.py --ui`.")
        print("Falling back to the built-in text prompt.\n")
        main()
        return 0

    if not (project_dir / "node_modules").is_dir():
        print("Ink UI dependencies are not installed.")
        print("Run `npm install` in this folder, then run `python refund.py --ui`.")
        print("Falling back to the built-in text prompt.\n")
        main()
        return 0

    command = [npx, "--no-install", "tsx", "src/cli.tsx"]
    try:
        completed = subprocess.run(command, cwd=project_dir)
    except OSError as exc:
        print(f"Failed to launch Ink UI: {exc}")
        print("Falling back to the built-in text prompt.\n")
        main()
        return 0
    return completed.returncode


def cli(argv: list[str] | None = None) -> int:
    """CLI entrypoint supporting interactive mode and JSON decision mode."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.decide:
        return run_decide_cli(args)
    if args.text:
        main()
        return 0
    if args.ui:
        return run_ui()

    # Default: prefer the React Ink UI when available.
    if ui_available() and shutil.which("npx") is not None:
        return run_ui()

    # If the Ink UI project is present but not ready, explain how to enable it.
    project_dir = Path(__file__).resolve().parent
    if (project_dir / "package.json").is_file():
        if shutil.which("npx") is None:
            print("Note: React Ink UI needs Node.js (npx) on PATH. Using text mode for now.\n")
        elif not (project_dir / "node_modules").is_dir():
            print("Note: React Ink UI deps missing. Run `npm install`, then `python refund.py --ui`.\n")

    main()
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
