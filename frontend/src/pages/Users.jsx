
import { useMemo, useState } from "react";
import {
  Plus,
  Search,
  Pencil,
  Lock,
  Unlock,
  Users as UsersIcon,
  X,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

const emptyForm = {
  username: "",
  fullName: "",
  email: "",
  password: "",
  role: "WH",
};

const roleLabels = {
  WH: "Warehouse Staff",
  MGR: "Manager",
  ADM: "System Administrator",
};

function Users() {
  const {
    users,
    currentUser,
    createUser,
    updateUser,
    setUserActive,
  } = useAuth();

  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");

  const [showModal, setShowModal] = useState(false);
  const [editingUser, setEditingUser] = useState(null);

  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState("");

  // Search and filter users.
  const filteredUsers = useMemo(() => {
    const keyword = search.trim().toLowerCase();

    return users.filter((user) => {
      const matchesSearch =
        user.username.toLowerCase().includes(keyword) ||
        user.fullName.toLowerCase().includes(keyword) ||
        user.email.toLowerCase().includes(keyword);

      const matchesRole =
        roleFilter === "ALL" ||
        user.role === roleFilter;

      const matchesStatus =
        statusFilter === "ALL" ||
        (statusFilter === "ACTIVE"
          ? user.active
          : !user.active);

      return (
        matchesSearch &&
        matchesRole &&
        matchesStatus
      );
    });
  }, [users, search, roleFilter, statusFilter]);

  // Open create-user modal.
  const openCreate = () => {
    setEditingUser(null);
    setForm(emptyForm);
    setError("");
    setShowModal(true);
  };

  // Open edit-user modal.
  const openEdit = (user) => {
    setEditingUser(user);

    setForm({
      username: user.username,
      fullName: user.fullName,
      email: user.email,
      password: "",
      role: user.role,
    });

    setError("");
    setShowModal(true);
  };

  // Create or update user.
  const handleSubmit = (event) => {
    event.preventDefault();
    setError("");

    if (
      !form.username.trim() ||
      !form.fullName.trim() ||
      !form.email.trim()
    ) {
      setError(
        "Please complete username, full name, and email."
      );
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email)) {
      setError("Please enter a valid email address.");
      return;
    }

    if (!editingUser && form.password.length < 6) {
      setError(
        "Password must contain at least 6 characters."
      );
      return;
    }

    if (
      editingUser &&
      form.password &&
      form.password.length < 6
    ) {
      setError(
        "A new password must contain at least 6 characters."
      );
      return;
    }

    const result = editingUser
      ? updateUser(editingUser.id, form)
      : createUser(form);

    if (!result.success) {
      setError(result.message);
      return;
    }

    setShowModal(false);
  };

  // Lock or unlock user.
  const handleToggleStatus = (user) => {
    const action = user.active ? "lock" : "unlock";

    if (
      !window.confirm(
        `Are you sure you want to ${action} ${user.username}?`
      )
    ) {
      return;
    }

    const result = setUserActive(user.id, !user.active);

    if (!result.success) {
      alert(result.message);
    }
  };

  const activeCount = users.filter(
    (user) => user.active
  ).length;

  const adminCount = users.filter(
    (user) => user.role === "ADM"
  ).length;

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">

      {/* Page header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">

        <div>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>Administration</span>
            <span>/</span>
            <span className="text-emerald-700">
              Users
            </span>
          </div>

          <h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">
            User Management
          </h1>

          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Create, update, and lock system user accounts.
          </p>
        </div>

        <button
          onClick={openCreate}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800"
        >
          <Plus size={18} />
          Create User
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">

        <SummaryCard
          title="Total Users"
          value={users.length}
        />

        <SummaryCard
          title="Active Users"
          value={activeCount}
        />

        <SummaryCard
          title="Administrator Accounts"
          value={adminCount}
        />

      </div>

      {/* User table */}
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">

        {/* Search and filters */}
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 dark:border-slate-800 lg:flex-row lg:items-center lg:justify-between">

          <div className="relative min-w-[220px] flex-1 lg:max-w-sm">
            <Search
              size={17}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />

            <input
              value={search}
              onChange={(event) =>
                setSearch(event.target.value)
              }
              placeholder="Search username, name, or email..."
              className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>

          <div className="flex flex-wrap gap-2">

            <select
              value={roleFilter}
              onChange={(event) =>
                setRoleFilter(event.target.value)
              }
              className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            >
              <option value="ALL">All roles</option>
              <option value="WH">Warehouse Staff</option>
              <option value="MGR">Manager</option>
              <option value="ADM">Administrator</option>
            </select>

            <select
              value={statusFilter}
              onChange={(event) =>
                setStatusFilter(event.target.value)
              }
              className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            >
              <option value="ALL">All statuses</option>
              <option value="ACTIVE">Active</option>
              <option value="LOCKED">Locked</option>
            </select>

          </div>
        </div>

        {/* Table */}
        <div className="overflow-x-auto">

          <table className="w-full min-w-[850px] text-left text-sm">

            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400">
              <tr>
                <th className="px-5 py-4">User</th>
                <th className="px-5 py-4">Username</th>
                <th className="px-5 py-4">Role</th>
                <th className="px-5 py-4">Status</th>
                <th className="px-5 py-4">Actions</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">

              {filteredUsers.map((user) => (
                <tr key={user.id}>

                  <td className="px-5 py-4">
                    <p className="font-semibold text-slate-800 dark:text-white">
                      {user.fullName}
                    </p>

                    <p className="mt-1 text-xs text-slate-500">
                      {user.email}
                    </p>
                  </td>

                  <td className="px-5 py-4 text-slate-600 dark:text-slate-300">
                    {user.username}
                  </td>

                  <td className="px-5 py-4">
                    <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                      {roleLabels[user.role]}
                    </span>
                  </td>

                  <td className="px-5 py-4">
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-semibold ${
                        user.active
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-red-50 text-red-700"
                      }`}
                    >
                      {user.active ? "Active" : "Locked"}
                    </span>
                  </td>

                  <td className="px-5 py-4">
                    <div className="flex items-center gap-2">

                      <button
                        onClick={() => openEdit(user)}
                        className="inline-flex items-center gap-1 rounded-lg px-3 py-2 text-blue-700 hover:bg-blue-50"
                      >
                        <Pencil size={15} />
                        Edit
                      </button>

                      <button
                        onClick={() =>
                          handleToggleStatus(user)
                        }
                        disabled={user.id === currentUser?.id}
                        className={`inline-flex items-center gap-1 rounded-lg px-3 py-2 disabled:cursor-not-allowed disabled:opacity-40 ${
                          user.active
                            ? "text-red-600 hover:bg-red-50"
                            : "text-emerald-700 hover:bg-emerald-50"
                        }`}
                      >
                        {user.active ? (
                          <Lock size={15} />
                        ) : (
                          <Unlock size={15} />
                        )}

                        {user.active ? "Lock" : "Unlock"}
                      </button>

                    </div>
                  </td>

                </tr>
              ))}

              {filteredUsers.length === 0 && (
                <tr>
                  <td
                    colSpan="5"
                    className="px-5 py-12 text-center text-slate-400"
                  >
                    No users found.
                  </td>
                </tr>
              )}

            </tbody>
          </table>
        </div>
      </section>

      {/* Create / Edit modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">

          <div className="w-full max-w-xl rounded-2xl bg-white shadow-xl dark:bg-slate-900">

            <div className="flex items-center justify-between border-b border-slate-200 p-5 dark:border-slate-800">

              <div>
                <h2 className="text-lg font-bold text-slate-800 dark:text-white">
                  {editingUser ? "Edit User" : "Create User"}
                </h2>

                <p className="mt-1 text-sm text-slate-500">
                  Assign one of the roles defined by the BA.
                </p>
              </div>

              <button
                onClick={() => setShowModal(false)}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"
              >
                <X size={19} />
              </button>
            </div>

            <form
              onSubmit={handleSubmit}
              className="space-y-4 p-5"
            >

              <FormField label="Full Name">
                <input
                  value={form.fullName}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      fullName: event.target.value,
                    })
                  }
                  className="form-input"
                  placeholder="Enter full name"
                />
              </FormField>

              <FormField label="Username">
                <input
                  value={form.username}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      username: event.target.value,
                    })
                  }
                  className="form-input"
                  placeholder="Enter username"
                />
              </FormField>

              <FormField label="Email">
                <input
                  type="email"
                  value={form.email}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      email: event.target.value,
                    })
                  }
                  className="form-input"
                  placeholder="name@example.com"
                />
              </FormField>

              <FormField
                label={
                  editingUser
                    ? "New Password (leave blank to keep current)"
                    : "Initial Password"
                }
              >
                <input
                  type="password"
                  value={form.password}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      password: event.target.value,
                    })
                  }
                  className="form-input"
                  placeholder={
                    editingUser
                      ? "Optional"
                      : "At least 6 characters"
                  }
                />
              </FormField>

              <FormField label="Role">
                <select
                  value={form.role}
                  onChange={(event) =>
                    setForm({
                      ...form,
                      role: event.target.value,
                    })
                  }
                  className="form-input"
                >
                  <option value="WH">
                    Warehouse Staff (WH)
                  </option>

                  <option value="MGR">
                    Manager (MGR)
                  </option>

                  <option value="ADM">
                    System Administrator (ADM)
                  </option>
                </select>
              </FormField>

              {error && (
                <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">
                  {error}
                </p>
              )}

              <div className="flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">

                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="rounded-lg border border-slate-200 px-4 py-2 text-sm text-slate-600 dark:border-slate-700 dark:text-slate-300"
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800"
                >
                  {editingUser
                    ? "Save Changes"
                    : "Create Account"}
                </button>

              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

// Summary card component.
function SummaryCard({ title, value }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">

      <div className="flex items-center gap-2 text-sm text-slate-500">
        <UsersIcon size={17} />
        {title}
      </div>

      <p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">
        {value}
      </p>

    </div>
  );
}

// Reusable form field component.
function FormField({ label, children }) {
  return (
    <label className="block">

      <span className="mb-1.5 block text-xs font-medium text-slate-600 dark:text-slate-300">
        {label}
      </span>

      {children}

    </label>
  );
}

export default Users;
