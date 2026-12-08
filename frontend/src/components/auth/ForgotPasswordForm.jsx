import { useState } from "react";
import { ArrowLeft, CheckCircle2, MessageSquareText, UserRound } from "lucide-react";
import { getApiErrorMessage } from "../../services/api";
import { requestPasswordReset } from "../../services/passwordResetsApi";

const inputClass = "w-full rounded-xl border border-slate-200 bg-white py-3 pl-10 pr-4 text-sm outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100 dark:border-slate-700 dark:bg-slate-800 dark:text-white";

/** "Forgot password": sends a request to the administrators, who reply in person. */
export default function ForgotPasswordForm({ initialUsername = "", onBack }) {
  const [username, setUsername] = useState(initialUsername);
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [sentMessage, setSentMessage] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    if (!username.trim()) return setError("Please enter your username.");
    setError("");
    setSending(true);
    try {
      const result = await requestPasswordReset(username.trim(), note.trim());
      setSentMessage(result.message);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, "Unable to send the request. Please try again."));
    } finally {
      setSending(false);
    }
  };

  if (sentMessage) {
    return <div className="mt-8 space-y-5">
      <div role="status" className="flex gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-4 text-sm text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
        <CheckCircle2 size={20} className="mt-0.5 shrink-0" />
        <div><p className="font-semibold">Request sent</p><p className="mt-1">{sentMessage}</p><p className="mt-2 text-xs">When you sign in with the temporary password, you will be asked to choose a new one.</p></div>
      </div>
      <button type="button" onClick={onBack} className="inline-flex items-center gap-2 text-sm font-semibold text-[#087078] hover:underline"><ArrowLeft size={16} /> Back to sign in</button>
    </div>;
  }

  return <form onSubmit={submit} className="mt-8 space-y-5">
    <p className="text-sm text-slate-500 dark:text-slate-400">Enter your username. The administrator will be notified, set a temporary password and give it to you directly.</p>
    <div>
      <label htmlFor="forgot-username" className="mb-2 block text-sm font-medium text-slate-700 dark:text-slate-200">Username</label>
      <div className="relative">
        <UserRound size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <input id="forgot-username" type="text" value={username} maxLength={50} onChange={(event) => setUsername(event.target.value)} autoComplete="username" placeholder="Enter your username" className={inputClass} />
      </div>
    </div>
    <div>
      <label htmlFor="forgot-note" className="mb-2 block text-sm font-medium text-slate-700 dark:text-slate-200">How can the administrator reach you? <span className="font-normal text-slate-400">(optional)</span></label>
      <div className="relative">
        <MessageSquareText size={18} className="absolute left-3 top-3.5 text-slate-400" />
        <textarea id="forgot-note" rows={2} value={note} maxLength={200} onChange={(event) => setNote(event.target.value)} placeholder="e.g. Zalo 0901 234 567, or at the warehouse desk" className={`${inputClass} resize-none`} />
      </div>
    </div>
    {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
    <button type="submit" disabled={sending} className="w-full rounded-xl bg-[#087078] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#07565B] disabled:cursor-not-allowed disabled:opacity-60">{sending ? "Sending..." : "Send Request"}</button>
    <button type="button" onClick={onBack} className="inline-flex items-center gap-2 text-sm font-semibold text-[#087078] hover:underline"><ArrowLeft size={16} /> Back to sign in</button>
  </form>;
}