import { useEffect, useState, type FormEvent } from "react";
import { api } from "./api";

type Instruction = {
  id: number;
  reference: string;
  beneficiary_name: string;
  currency: string;
  amount: string;
  source_label: string;
  status: string;
  flagged: boolean;
  notice: string;
};

function statusLabel(status: string) {
  const labels: Record<string, string> = {
    submitted: "Waiting for the first approval.",
    awaiting_second: "Waiting for a second, different approver.",
    awaiting_screening: "Waiting for a person to release or hold.",
    sent: "Released. Demonstration only. No money moved.",
    returned: "Held and returned.",
    rejected: "Rejected.",
  };
  return labels[status] || status;
}

export function Payments() {
  const [rows, setRows] = useState<Instruction[]>([]);
  const [message, setMessage] = useState("");

  const load = async () => {
    setRows(await api<Instruction[]>("/customer/payments"));
  };

  useEffect(() => {
    load().catch((error: Error) => setMessage(error.message));
  }, []);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setMessage("");
    try {
      await api("/customer/payments", {
        method: "POST",
        body: JSON.stringify({
          beneficiary_name: form.get("beneficiary_name"),
          currency: form.get("currency"),
          amount: form.get("amount"),
          source_label: form.get("source_label"),
        }),
      });
      event.currentTarget.reset();
      setMessage("Instruction submitted. Two different people must approve it, then a person screens it.");
      await load();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "The instruction could not be saved.");
    }
  };

  return (
    <div className="stack">
      <section className="panel">
        <div className="panel-head">
          <h2>Payment instruction</h2>
        </div>
        <p>Demonstration data. This does not move money. A flagged name waits until a person chooses release or hold.</p>
        <form className="form-grid" onSubmit={submit}>
          <label>Beneficiary name<input name="beneficiary_name" required /></label>
          <label>Currency
            <select name="currency" defaultValue="USD">
              <option>USD</option>
              <option>EUR</option>
              <option>GBP</option>
            </select>
          </label>
          <label>Amount<input name="amount" required inputMode="decimal" placeholder="250.00" /></label>
          <label>Source account<input name="source_label" required placeholder="Demonstration USD account" /></label>
          {message && <p className="form-message">{message}</p>}
          <button className="btn" type="submit">Submit instruction</button>
        </form>
      </section>
      <section className="panel">
        <div className="panel-head"><h2>Your instructions</h2></div>
        {rows.length === 0 && <p>No instructions yet.</p>}
        {rows.map((row) => (
          <article key={row.id}>
            <strong>{row.reference}</strong> {row.beneficiary_name} · {row.currency} {row.amount}
            <p>From {row.source_label}. {statusLabel(row.status)}{row.flagged ? " The name is on the demonstration watchlist." : ""}</p>
          </article>
        ))}
      </section>
    </div>
  );
}
