import React, { useMemo, useState } from "react";
import { Box, Text, useApp } from "ink";
import SelectInput from "ink-select-input";
import TextInput from "ink-text-input";
import {
  decideRefund,
  type DecisionResult,
  type EngineResult,
  type PaymentMethod,
} from "./decide.js";

type Step = "days" | "bill" | "opened" | "amount" | "payment" | "result";

type Answers = {
  days?: number;
  bill?: boolean;
  opened?: boolean;
  amount?: number;
  payment?: PaymentMethod;
};

const yesNoItems = [
  { label: "Yes", value: "yes" },
  { label: "No", value: "no" },
];

const paymentItems = [
  { label: "Cash", value: "cash" },
  { label: "UPI", value: "upi" },
];

const COFFEE_LOGO = [
  "    ( (    ( (",
  "     ) )    ) )",
  "  ..............",
  "  |  .------.  |]",
  "  |  |~chai~|  |",
  "  \\__'------'__/",
  "    `--------'",
];

function decisionColor(decision: DecisionResult["decision"]): "green" | "red" | "yellow" {
  if (decision === "Approve") return "green";
  if (decision === "Reject") return "red";
  return "yellow";
}

function parseNonNegativeInt(raw: string): number | null {
  const trimmed = raw.trim();
  if (!/^\d+$/.test(trimmed)) return null;
  const n = Number(trimmed);
  if (!Number.isInteger(n) || n < 0) return null;
  return n;
}

function parseAmount(raw: string): number | null {
  const cleaned = raw.replace(/[,₹\s]|INR/gi, "").trim();
  if (!/^\d+(\.\d+)?$/.test(cleaned)) return null;
  const n = Number(cleaned);
  if (!Number.isFinite(n) || n < 0) return null;
  return n;
}

function formatMoney(amount: number): string {
  return Number.isInteger(amount) ? String(amount) : amount.toFixed(2);
}

export default function App() {
  const { exit } = useApp();
  const [step, setStep] = useState<Step>("days");
  const [answers, setAnswers] = useState<Answers>({});
  const [input, setInput] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<DecisionResult | null>(null);

  const title = useMemo(() => "Chai Corner Cafe", []);

  function applyEngineResult(nextAnswers: Answers, engine: EngineResult) {
    if (engine.status === "error") {
      setError(engine.error);
      return;
    }
    if (engine.status === "decision") {
      setResult(engine);
      setStep("result");
      // Exit on next tick so the final frame renders.
      setTimeout(() => exit(), 80);
      return;
    }

    // Continue to the next SOP-relevant question.
    setStep(engine.next);
  }

  function submitDays() {
    const days = parseNonNegativeInt(input);
    if (days === null) {
      setError("Enter a whole non-negative number of days (e.g., 0, 3, 7).");
      return;
    }
    const next: Answers = { ...answers, days };
    setAnswers(next);
    setInput("");
    setError(null);
    applyEngineResult(next, decideRefund(next));
  }

  function submitBill(value: string) {
    const bill = value === "yes";
    const next: Answers = { ...answers, bill };
    setAnswers(next);
    setError(null);
    applyEngineResult(next, decideRefund(next));
  }

  function submitOpened(value: string) {
    const opened = value === "yes";
    const next: Answers = { ...answers, opened };
    setAnswers(next);
    setError(null);
    applyEngineResult(next, decideRefund(next));
  }

  function submitAmount() {
    const amount = parseAmount(input);
    if (amount === null) {
      setError("Enter a valid non-negative INR amount (e.g., 250 or 1499.50).");
      return;
    }
    const next: Answers = { ...answers, amount };
    setAnswers(next);
    setInput("");
    setError(null);
    // Amount alone can't finalize (payment still needed), but we ask next step directly.
    setStep("payment");
  }

  function submitPayment(value: string) {
    const payment = value as PaymentMethod;
    const next: Answers = { ...answers, payment };
    setAnswers(next);
    setError(null);
    applyEngineResult(next, decideRefund(next));
  }

  return (
    <Box flexDirection="column" paddingX={1} paddingY={1}>
      <Box borderStyle="round" borderColor="magenta" paddingX={1} flexDirection="column">
        <Box>
          <Box flexDirection="column" marginRight={2}>
            {COFFEE_LOGO.map((line, index) => (
              <Text
                key={index}
                color={index < 2 ? "cyan" : index < 5 ? "yellow" : "green"}
                bold={index === 4}
              >
                {line}
              </Text>
            ))}
          </Box>
          <Box flexDirection="column" justifyContent="center">
            <Text bold color="magentaBright">
              ☕ {title}
            </Text>
            <Text bold color="greenBright">
              Refund Checker
            </Text>
            <Text color="cyan">Interactive SOP check (React Ink + Python)</Text>
            <Text dimColor>Source: Cafe refund SOP.pdf</Text>
          </Box>
        </Box>
      </Box>

      <Box marginTop={1} flexDirection="column">
        <Text color="blueBright" bold>
          Answers (one question at a time):
        </Text>
        {typeof answers.days === "number" && <Text color="white">• Days since purchase: <Text color="cyan">{answers.days}</Text></Text>}
        {typeof answers.bill === "boolean" && (
          <Text color="white">
            • Bill shown: <Text color={answers.bill ? "green" : "red"}>{answers.bill ? "Yes" : "No"}</Text>
          </Text>
        )}
        {typeof answers.opened === "boolean" && (
          <Text color="white">
            • Item opened: <Text color={answers.opened ? "red" : "green"}>{answers.opened ? "Yes" : "No"}</Text>
          </Text>
        )}
        {typeof answers.amount === "number" && (
          <Text color="white">
            • Amount: <Text color="yellow">INR {formatMoney(answers.amount)}</Text>
          </Text>
        )}
        {answers.payment && (
          <Text color="white">
            • Paid by: <Text color="magenta">{answers.payment.toUpperCase()}</Text>
          </Text>
        )}
      </Box>

      <Box marginTop={1} flexDirection="column" borderStyle="single" borderColor="cyan" paddingX={1}>
        {step === "days" && (
          <Box flexDirection="column">
            <Text bold color="cyanBright">How many days ago was the purchase?</Text>
            <Box>
              <Text color="green">{"> "}</Text>
              <TextInput
                value={input}
                onChange={setInput}
                onSubmit={submitDays}
                placeholder="e.g. 3"
              />
            </Box>
            <Text color="gray">Rule 1: refund allowed only within 7 days of purchase.</Text>
          </Box>
        )}

        {step === "bill" && (
          <Box flexDirection="column">
            <Text bold color="cyanBright">Does the customer have the bill?</Text>
            <SelectInput items={yesNoItems} onSelect={(item) => submitBill(String(item.value))} />
            <Text color="gray">Rule 2: customer must show the bill.</Text>
          </Box>
        )}

        {step === "opened" && (
          <Box flexDirection="column">
            <Text bold color="cyanBright">Has the food or drink been opened?</Text>
            <SelectInput items={yesNoItems} onSelect={(item) => submitOpened(String(item.value))} />
            <Text color="gray">Rule 3: opened food/drink gets no refund.</Text>
          </Box>
        )}

        {step === "amount" && (
          <Box flexDirection="column">
            <Text bold color="cyanBright">What is the refund amount (INR)?</Text>
            <Box>
              <Text color="yellow">{"₹ "}</Text>
              <TextInput
                value={input}
                onChange={setInput}
                onSubmit={submitAmount}
                placeholder="e.g. 1200"
              />
            </Box>
            <Text color="gray">Rule 4: refunds above INR 1500 need manager approval.</Text>
          </Box>
        )}

        {step === "payment" && (
          <Box flexDirection="column">
            <Text bold color="cyanBright">How did the customer pay?</Text>
            <SelectInput items={paymentItems} onSelect={(item) => submitPayment(String(item.value))} />
            <Text color="gray">Payout rule: refund is paid back the same way (cash/UPI).</Text>
          </Box>
        )}

        {step === "result" && result && (
          <Box flexDirection="column" marginTop={0}>
            <Text bold color={decisionColor(result.decision)}>
              Decision: {result.decision.toUpperCase()}
            </Text>
            <Text color="white">Reason: {result.reason}</Text>
            {result.payout_method && (
              <Text color="greenBright">
                Payout method: {result.payout_method.toUpperCase()} (same as original payment)
              </Text>
            )}
          </Box>
        )}
      </Box>

      {error && (
        <Box marginTop={1}>
          <Text color="redBright">⚠ Error: {error}</Text>
        </Box>
      )}

      {step !== "result" && (
        <Box marginTop={1}>
          <Text dimColor>Use arrows/enter for choices, type for inputs. Ctrl+C to exit.</Text>
        </Box>
      )}
    </Box>
  );
}
