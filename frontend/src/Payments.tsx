import { useEffect, useState } from "react";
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
    setRows(await api<Instruction[]>("/employee/payments"));
  };

  useEffect(() => {
    load().catch((error: Error) => setMessage(error.message));
  }, []);

  const act = async (id: number, path: string, body?: object) => {
    setMessage("");
    try {
      await api(`/employee/payments/${id}/${path}`, {
        method: "POST",
        body: body ? JSON.stringify(body) : undefined,
      });
      await load();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "The action could not be completed.");
    }
  };

  return (
    <>
      <div className="page-head">
        <h1>Payment instructions</h1>
        <p>Demonstration data. Two different reviewers must approve. A person then chooses release or hold. Nothing here moves money. The second reviewer is the employee email with .second before the @ sign, and the same password.</p>
      </div>
      {message && <p className="form-message">{message}</p>}
      <section className="table-card">
        {rows.length === 0 && <p>No instructions yet.</p>}
        {rows.map((row) => (
          <article key={row.id} className="panel">
            <strong>{row.reference}</strong> {row.beneficiary_name} · {row.currency} {row.amount}
            <p>From {row.source_label}. {statusLabel(row.status)}{row.flagged ? " The name is on the demonstration watchlist." : ""}</p>
            {(row.status === "submitted" || row.status === "awaiting_second") && (
              <>
                <button className="primary-button" type="button" onClick={() => act(row.id, "approve")}>Approve</button>
                <button className="primary-button" type="button" onClick={() => act(row.id, "reject")}>Reject</button>
              </>
            )}
            {row.status === "awaiting_screening" && (
              <>
                <button className="primary-button" type="button" onClick={() => act(row.id, "screen", { decision: "release" })}>Release</button>
                <button className="primary-button" type="button" onClick={() => act(row.id, "screen", { decision: "hold" })}>Hold</button>
              </>
            )}
          </article>
        ))}
      </section>
    </>
  );
}
