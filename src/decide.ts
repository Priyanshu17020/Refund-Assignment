import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

export type Decision = "Approve" | "Reject" | "Ask manager";
export type PaymentMethod = "cash" | "upi";

export type DecisionResult = {
  status: "decision";
  decision: Decision;
  reason: string;
  payout_method: PaymentMethod | null;
};

export type ContinueResult = {
  status: "continue";
  next: "bill" | "opened" | "amount" | "payment";
};

export type ErrorResult = {
  status: "error";
  error: string;
  missing?: string[];
};

export type EngineResult = DecisionResult | ContinueResult | ErrorResult;

export type DecideInput = {
  days: number;
  bill?: boolean;
  opened?: boolean;
  amount?: number;
  payment?: PaymentMethod;
};

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const PROJECT_ROOT = path.resolve(__dirname, "..");
const REFUND_PY = path.join(PROJECT_ROOT, "refund.py");

function pythonCommand(): string {
  // Prefer the Windows launcher/python on PATH; fall back to "python".
  return process.env.PYTHON ?? "python";
}

export function decideRefund(input: DecideInput): EngineResult {
  const args = [REFUND_PY, "--decide", "--days", String(input.days)];

  if (typeof input.bill === "boolean") {
    args.push("--bill", input.bill ? "yes" : "no");
  }
  if (typeof input.opened === "boolean") {
    args.push("--opened", input.opened ? "yes" : "no");
  }
  if (typeof input.amount === "number") {
    args.push("--amount", String(input.amount));
  }
  if (input.payment) {
    args.push("--payment", input.payment);
  }

  const result = spawnSync(pythonCommand(), args, {
    cwd: PROJECT_ROOT,
    encoding: "utf8",
    windowsHide: true,
  });

  if (result.error) {
    return {
      status: "error",
      error: `Failed to run Python refund engine: ${result.error.message}`,
    };
  }

  const stdout = (result.stdout ?? "").trim();
  if (!stdout) {
    const stderr = (result.stderr ?? "").trim();
    return {
      status: "error",
      error: stderr || "Python refund engine returned no output.",
    };
  }

  try {
    const parsed = JSON.parse(stdout) as EngineResult | Omit<DecisionResult, "status">;
    // Backward/defensive handling: accept a plain decision object too.
    if ("decision" in parsed && !("status" in parsed)) {
      return { status: "decision", ...(parsed as Omit<DecisionResult, "status">) };
    }
    return parsed as EngineResult;
  } catch {
    const stderr = (result.stderr ?? "").trim();
    return {
      status: "error",
      error: `Invalid JSON from refund engine: ${stdout}${stderr ? `\n${stderr}` : ""}`,
    };
  }
}
