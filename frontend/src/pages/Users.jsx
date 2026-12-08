import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Plus, Search, Pencil, Lock, Unlock, Users as UsersIcon, X, KeyRound, RefreshCw,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import useUrlSearch from "../hooks/useUrlSearch";
import ResetRequestsPanel from "../components/users/ResetRequestsPanel";
import { announceResetRequestsChanged } from "../services/passwordResetsApi";

const emptyForm = {
  username: "",
  fullName: "",
  email: "",
  temporaryPassword: "",
  role: "WH",
};

const roleLabels = {
  WH: "Warehouse Staff",
  MGR: "Manager",
  ADM: "System Administrator",
};

function Users() {
  const {
    currentUser, loadUsers, createUser, updateUser, resetUserPassword,
  } = useAuth();

  const [users, setUsers] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");
  const [search, setSearch] = useUrlSearch();
  const [roleFilter, setRoleFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [showModal, setShowModal] = useState(false);
  const [editingUser, setEditingUser] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    setPageError("");
    const result = await loadUsers({
      search: search.trim() || undefined,
      role: roleFilter === "ALL" ? undefined : roleFilter,
      status: statusFilter === "ALL" ? undefined : statusFilter,
    });
    if (result.success) {
      setUsers(result.users);
      setTotal(result.total);
    } else {
      setPageError(result.message);
    }
    setLoading(false);
  }, [loadUsers, search, roleFilter, statusFilter]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const activeCount = useMemo(
    () => users.filter((user) => user.status === "ACTIVE").length,
    [users]
  );
  const adminCount = useMemo(
    () => users.filter((user) => user.role === "ADM").length,
    [users]
  );

  const openCreate = () => {
    setEditingUser(null);
    setForm(emptyForm);
    setError("");
    setShowModal(true);
  };

  const openEdit = (user) => {
    setEditingUser(user);
    setForm({
      username: user.username,
      fullName: user.fullName || "",
      email: user.email || "",
      temporaryPassword: "",
      role: user.role,
    });
    setError("");
    setShowModal(true);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    if (!form.fullName.trim()) {
      setError("Please enter the user's full name.");
      return;
    }
    if (!editingUser && !/^[a-z0-9._-]{3,50}$/i.test(form.username.trim())) {
      setError("Username must be 3–50 characters and use letters, numbers, dots, underscores, or hyphens.");
      return;
    }
    if (form.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (!editingUser && !form.temporaryPassword) {
      setError("Please enter a temporary password.");
      return;
    }

    setSaving(true);
    const result = editingUser
      ? await updateUser(editingUser.id, {
          fullName: form.fullName,
          email: form.email,
          role: form.role,
        })
      : await createUser(form);
    setSaving(false);

    if (!result.success) {
      setError(result.message);
      return;
    }

    setShowModal(false);
    await fetchUsers();
  };

  const handleToggleStatus = async (user) => {
    const isActive = user.status === "ACTIVE";
    const action = isActive ? "lock" : "unlock";

    if (user.id === currentUser?.id) {
      window.alert("You cannot change the status of your own account.");
      return;
    }
    if (!window.confirm(`Are you sure you want to ${action} ${user.username}?`)) return;

    const result = await updateUser(user.id, {
      status: isActive ? "LOCKED" : "ACTIVE",
    });
    if (!result.success) {
      window.alert(result.message);
      return;
    }
    await fetchUsers();
  };

  const handleResetPassword = async (user) => {
    const temporaryPassword = window.prompt(
      `Enter a new temporary password for ${user.username}:`
    );
    if (temporaryPassword === null) return;
    if (!temporaryPassword) {
      window.alert("Temporary password cannot be empty.");
      return;
    }
    if (!window.confirm(`Reset the password for ${user.username}?`)) return;

    const result = await resetUserPassword(user.id, temporaryPassword);
    if (!result.success) {
      window.alert(result.message);
      return;
    }
    window.alert("Temporary password has been set. The user will be required to change it after signing in.");
    announceResetRequestsChanged(); // a waiting 'forgot password' request of this user is now handled
    await fetchUsers();
  };

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>Administration</span><span>/</span>
            <span className="text-emerald-700">Users</span>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">User Management</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Create, update, reset passwords, and lock system user accounts.
          </p>
        </div>
        <button onClick={openCreate} className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800">
          <Plus size={18} /> Create User
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <SummaryCard title="Total Users" value={total} />
        <SummaryCard title="Active Users (current result)" value={activeCount} />
        <SummaryCard title="Administrator Accounts (current result)" value={adminCount} />
      </div>
      <ResetRequestsPanel onChanged={fetchUsers} />
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative min-w-[220px] flex-1 lg:max-w-sm">
            <Search size={17} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search username, name, or email..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" />
          </div>
          <div className="flex flex-wrap gap-2">
            <select value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white">
              <option value="ALL">All roles</option><option value="WH">Warehouse Staff</option><option value="MGR">Manager</option><option value="ADM">Administrator</option>
            </select>
            <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white">
              <option value="ALL">All statuses</option><option value="ACTIVE">Active</option><option value="LOCKED">Locked</option>
            </select>
            <button onClick={fetchUsers} title="Refresh users" className="rounded-lg border border-slate-200 p-2.5 text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"><RefreshCw size={17} /></button>
          </div>
        </div>

        {pageError && <p role="alert" className="m-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">{pageError}</p>}

        <div className="overflow-x-auto">
          <table className="w-full min-w-[950px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400">
              <tr><th className="px-5 py-4">User</th><th className="px-5 py-4">Username</th><th className="px-5 py-4">Role</th><th className="px-5 py-4">Status</th><th className="px-5 py-4">Last Login</th><th className="px-5 py-4">Actions</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {loading ? (
                <tr><td colSpan="6" className="px-5 py-12 text-center text-slate-400">Loading user accounts...</td></tr>
              ) : users.length === 0 ? (
                <tr><td colSpan="6" className="px-5 py-12 text-center text-slate-400">No users found.</td></tr>
              ) : users.map((user) => {
                const isActive = user.status === "ACTIVE";
                return (
                  <tr key={user.id}>
                    <td className="px-5 py-4">
                      <p className="font-semibold text-slate-800 dark:text-white">{user.fullName}</p>
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{user.email || "No email"}</p>
                      {user.mustChangePassword && <span className="mt-1 inline-block text-xs text-amber-600">Password change required</span>}
                    </td>
                    <td className="px-5 py-4 text-slate-600 dark:text-slate-300">{user.username}</td>
                    <td className="px-5 py-4"><span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">{roleLabels[user.role] || user.role}</span></td>
                    <td className="px-5 py-4">
                      <span className={`rounded-full px-3 py-1 text-xs font-semibold ${isActive ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>{isActive ? "Active" : "Locked"}</span>
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-500 dark:text-slate-400">{user.last_login_at ? new Date(user.last_login_at).toLocaleString() : "Never"}</td>
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-1">
                        <button onClick={() => openEdit(user)} className="inline-flex items-center gap-1 rounded-lg px-2.5 py-2 text-blue-700 hover:bg-blue-50"><Pencil size={15} /> Edit</button>
                        <button onClick={() => handleResetPassword(user)} className="inline-flex items-center gap-1 rounded-lg px-2.5 py-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"><KeyRound size={15} /> Reset</button>
                        <button onClick={() => handleToggleStatus(user)} disabled={user.id === currentUser?.id} className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-2 disabled:cursor-not-allowed disabled:opacity-40 ${isActive ? "text-red-600 hover:bg-red-50" : "text-emerald-700 hover:bg-emerald-50"}`}>
                          {isActive ? <Lock size={15} /> : <Unlock size={15} />}{isActive ? "Lock" : "Unlock"}
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-xl rounded-2xl bg-white shadow-xl dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 p-5 dark:border-slate-800">
              <div>
                <h2 className="text-lg font-bold text-slate-800 dark:text-white">{editingUser ? "Edit User" : "Create User"}</h2>
                <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Assign one of the roles defined by the BA.</p>
              </div>
              <button onClick={() => setShowModal(false)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"><X size={19} /></button>
            </div>
            <form onSubmit={handleSubmit} className="space-y-4 p-5">
              <FormField label="Full Name">
                <input required maxLength={100} value={form.fullName} onChange={(event) => setForm({ ...form, fullName: event.target.value })} className="form-input" placeholder="Enter full name" />
              </FormField>
              <FormField label="Username">
                <input required disabled={Boolean(editingUser)} minLength={3} maxLength={50} value={form.username} onChange={(event) => setForm({ ...form, username: event.target.value.toLowerCase() })} className="form-input disabled:opacity-60" placeholder="e.g. an.nguyen" />
              </FormField>
              <FormField label="Email (optional)">
                <input type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} className="form-input" placeholder="name@example.com" />
              </FormField>
              {!editingUser && (
                <FormField label="Temporary Password">
                  <input required type="password" maxLength={128} value={form.temporaryPassword} onChange={(event) => setForm({ ...form, temporaryPassword: event.target.value })} className="form-input" placeholder="Set a temporary password" />
                </FormField>
              )}
              <FormField label="Role">
                <select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value })} className="form-input">
                  <option value="WH">Warehouse Staff (WH)</option><option value="MGR">Manager (MGR)</option><option value="ADM">System Administrator (ADM)</option>
                </select>
              </FormField>
              {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</p>}
              <div className="flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">
                <button type="button" onClick={() => setShowModal(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300">Cancel</button>
                <button type="submit" disabled={saving} className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-60">{saving ? "Saving..." : editingUser ? "Save Changes" : "Create Account"}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function SummaryCard({ title, value }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400"><UsersIcon size={17} />{title}</div>
      <p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p>
    </div>
  );
}

function FormField({ label, children }) {
  return <label className="block"><span className="mb-1.5 block text-xs font-medium text-slate-600 dark:text-slate-300">{label}</span>{children}</label>;
}

export default Users;
