import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  Boxes,
  Eye,
  EyeOff,
  LockKeyhole,
  UserRound,
} from "lucide-react";
import ForgotPasswordForm from "../components/auth/ForgotPasswordForm";
import { useAuth } from "../context/AuthContext";

function Login() {
  const { login, isAuthenticated, authLoading } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [forgotOpen, setForgotOpen] = useState(false);

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-100 dark:bg-slate-950">
        <p className="text-sm text-slate-500 dark:text-slate-400">Checking your session...</p>
      </div>
    );
  }

  if (isAuthenticated) return <Navigate to="/" replace />;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (!username.trim() || !password) {
      setError("Please enter both username and password.");
      return;
    }

    setLoading(true);
    const result = await login(username, password);
    setLoading(false);

    if (!result.success) {
      setError(result.message);
      return;
    }

    const destination = result.user?.mustChangePassword
      ? "/change-password"
      : location.state?.from?.pathname || "/";
    navigate(destination, { replace: true });
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4 py-10 dark:bg-slate-950">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-3xl bg-white shadow-xl dark:bg-slate-900 md:grid-cols-2">
        <div className="hidden flex-col justify-between bg-[#07565B] p-10 text-white md:flex">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/15 dark:bg-slate-900">
              <Boxes size={26} />
            </div>
            <span className="text-2xl font-bold">StockFlow</span>
          </div>
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.2em] text-emerald-200">
              Inventory Management System
            </p>
            <h1 className="mt-4 text-4xl font-bold leading-tight">
              Manage your stock with confidence.
            </h1>
            <p className="mt-5 max-w-sm text-sm leading-6 text-teal-100">
              A centralized workspace for products, warehouses, goods receipts, and inventory operations.
            </p>
          </div>
          <p className="text-xs text-teal-200">StockFlow · Retail Operations</p>
        </div>

        <div className="p-7 sm:p-10">
          <div className="mb-8 flex items-center gap-3 md:hidden">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#07565B] text-white">
              <Boxes size={23} />
            </div>
            <span className="text-xl font-bold text-slate-800 dark:text-white">StockFlow</span>
          </div>

          <h2 className="text-2xl font-bold text-slate-800 dark:text-white">{forgotOpen ? "Forgot password" : "Welcome back"}</h2>
          {!forgotOpen && <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
            Sign in with the account provided by your administrator.
          </p>}

          {forgotOpen ? <ForgotPasswordForm initialUsername={username} onBack={() => setForgotOpen(false)} /> : <form onSubmit={handleSubmit} className="mt-8 space-y-5">
            <div>
              <label className="mb-2 block text-sm font-medium text-slate-700 dark:text-slate-200">
                Username
              </label>
              <div className="relative">
                <UserRound size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  autoComplete="username"
                  placeholder="Enter your username"
                  className="w-full rounded-xl border border-slate-200 bg-white py-3 pl-10 pr-4 text-sm outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>
            </div>

            <div>
              <div className="mb-2 flex items-center justify-between">
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">
                  Password
                </label>
                <button type="button" onClick={() => { setError(""); setForgotOpen(true); }} className="text-xs font-semibold text-[#087078] hover:underline">
                  Forgot password?
                </button>
              </div>
              <div className="relative">
                <LockKeyhole size={18} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-slate-200 bg-white py-3 pl-10 pr-12 text-sm outline-none transition focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((visible) => !visible)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:text-slate-400 dark:hover:text-slate-200"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            {error && (
              <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-[#087078] px-4 py-3 text-sm font-semibold text-white transition hover:bg-[#07565B] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </form>}

          <p className="mt-7 text-center text-xs text-slate-400">
            Need an account? Please contact your system administrator.
          </p>
        </div>
      </div>
    </div>
  );
}

export default Login;
