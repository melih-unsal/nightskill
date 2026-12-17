import { useEffect, useState } from "react";
import { api } from "../api";

/** A question a run asks while it runs (see nightskill/human.py): a site's login, a 2FA code, or to sign in
 *  yourself through another site (Google, Microsoft, a company SSO). */
export type InputQuestion = {
  request_id: string;
  kind: "credentials" | "otp" | "sso" | string;
  provider?: string;
  how?: string;
  host?: string;
  url?: string;
  reason?: string;
  user_label?: string;
  pass_label?: string;
  prompt?: string;
  digits?: number;
  error?: string;
};

/** The dialog for it. What you type goes to the run only (and, for a login you choose to save, to the
 *  data folder of this machine): never to the models, the events or the logs. */
export default function InputDialog({ runId, question, onDone }: { runId: string; question: InputQuestion; onDone: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [save, setSave] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setUsername("");
    setPassword("");
    setCode("");
    setError(null);
  }, [question.request_id]);

  const send = async (action: "submit" | "skip") => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/runs/${runId}/input`, {
        request_id: question.request_id, action, save,
        ...(action === "submit" && question.kind === "credentials" ? { username, password } : {}),
        ...(action === "submit" && question.kind === "otp" ? { code } : {}),
      });
      onDone();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  if (question.kind === "sso") {
    return (
      <div className="modal" role="dialog" aria-label="Sign in needed">
        <form className="card" onSubmit={(e) => { e.preventDefault(); send("submit"); }}>
          <h2>Sign in to {question.host} with {question.provider || "single sign-on"}</h2>
          <p>{question.how || `${question.host} signs in through another site. Sign in yourself, then say you are done.`}</p>
          <p className="muted small">
            nightskill never types a password into Google, Microsoft or your company's sign in page. The session you
            start is saved, so the agents and the generated tools go on signed in.
          </p>
          {question.error && <p className="error">{question.error}</p>}
          {error && <p className="error">{error}</p>}
          <div className="row">
            <button className="btn primary" type="submit" disabled={busy}>I have signed in</button>
            <button className="btn" type="button" disabled={busy} onClick={() => send("skip")}>Continue without signing in</button>
          </div>
        </form>
      </div>
    );
  }

  if (question.kind === "otp") {
    return (
      <div className="modal" role="dialog" aria-label="Security code needed">
        <form className="card" onSubmit={(e) => { e.preventDefault(); if (code.trim()) send("submit"); }}>
          <h2>Security code for {question.host}</h2>
          <p>{question.prompt || "The site asks for a security code."}</p>
          <p className="muted small">
            Type the code the site sent you. After this login the browser session is saved, so the next runs and the
            generated tools start logged in and the site does not ask again.
          </p>
          {question.error && <p className="error small">The site said: {question.error}</p>}
          <div className="row">
            <input aria-label="Security code" autoFocus autoComplete="one-time-code" inputMode="numeric" value={code}
              maxLength={question.digits || 12} size={10} onChange={(e) => setCode(e.target.value.trim())} />
            <button className="btn primary" type="submit" disabled={busy || !code.trim()}>Verify</button>
            <button className="btn" type="button" disabled={busy} onClick={() => send("skip")}>Skip</button>
          </div>
          {error && <p className="error small">{error}</p>}
        </form>
      </div>
    );
  }

  return (
    <div className="modal" role="dialog" aria-label="Log in">
      <form className="card" onSubmit={(e) => { e.preventDefault(); if (username && password) send("submit"); }}>
        <h2>Log in to {question.host}</h2>
        <p>{question.reason || "The first page of the app asks to log in."}</p>
        <p className="muted small">
          nightskill types this into the site's own login form. It is never sent to a model, and it is not in the run's
          events or logs. Saved logins are on the Settings page.
        </p>
        <div className="form-grid">
          <label>{question.user_label || "User name"}
            <input aria-label="User name" autoFocus autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
          </label>
          <label>{question.pass_label || "Password"}
            <input aria-label="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
        </div>
        <label className="row small">
          <input type="checkbox" checked={save} onChange={(e) => setSave(e.target.checked)} /> Save this login for {question.host}
        </label>
        <div className="row">
          <button className="btn primary" type="submit" disabled={busy || !username || !password}>Log in</button>
          <button className="btn" type="button" disabled={busy} onClick={() => send("skip")}>Continue without logging in</button>
        </div>
        {error && <p className="error small">{error}</p>}
      </form>
    </div>
  );
}
