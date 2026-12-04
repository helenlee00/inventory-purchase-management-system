import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { KeyRound } from "lucide-react";
import { useAuth } from "../context/AuthContext";

function ChangePassword() {
  const { changePassword, logout, currentUser } = useAuth();
  const navigate = useNavigate();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setSuccess("");

    if (newPassword !== confirmPassword) {
      setError("The new password and confirmation do not match.");
      return;
    }
    if (newPassword.length < 8) {
      setError("The new password must contain at least 8 characters.");
      return;
    }

    setLoading(true);
    const result = await changePassword(currentPassword, newPassword);
    setLoading(false);

    if (!result.success) {
      setError(result.message);
      return;
    }

    setSuccess("Password changed successfully.");
    navigate("/", { replace: true });
  };

  return (
    <div className="flex min-h-[calc(100vh-130px)] items-center justify-center">
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-7 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">
          <KeyRound size={23} />
        </div>
        <h1 className="text-2xl font-bold text-slate-800 dark:text-white">Change your password</h1>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
          {currentUser?.mustChangePassword
            ? "You must change your temporary password before continuing."
            : "Update your account password."}
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <Field label="Current password" value={currentPassword} onChange={setCurrentPassword} />
          <Field label="New password" value={newPassword} onChange={setNewPassword} />
          <Field label="Confirm new password" value={confirmPassword} onChange={setConfirmPassword} />
          {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
          {success && <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{success}</p>}
          <button disabled={loading} className="w-full rounded-lg bg-emerald-700 px-4 py-3 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-60">
            {loading ? "Saving..." : "Update password"}
          </button>
          {!currentUser?.mustChangePassword && (
            <button type="button" onClick={() => navigate(-1)} className="w-full rounded-lg border border-slate-200 px-4 py-3 text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300">
              Cancel
            </button>
          )}
        </form>
      </div>
    </div>
  );
}

function Field({ label, value, onChange }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-200">{label}</span>
      <input
        required
        type="password"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        autoComplete="current-password"
        className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
      />
    </label>
  );
}

export default ChangePassword;
