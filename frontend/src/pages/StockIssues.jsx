import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, ClipboardList, Clock3, Eye, Plus, Search, XCircle } from "lucide-react";
import IssuePhotos from "../components/stock-issues/IssuePhotos";
import StockIssueModal from "../components/stock-issues/StockIssueModal";
import { needsPhoto } from "../components/stock-issues/photoLimits";
import { useAuth } from "../context/AuthContext";
import { getApiErrorMessage } from "../services/api";
import { listProducts } from "../services/catalogApi";
import {
  approveStockIssue,
  cancelStockIssue,
  confirmStockIssue,
  createStockIssue,
  listInventory,
  listStockIssues,
  listWarehouses,
  rejectStockIssue,
  submitStockIssue,
  updateStockIssue,
} from "../services/operationsApi";
import useUrlSearch from "../hooks/useUrlSearch";

const typeLabels = {
  SALE: "Sale",
  DAMAGED_EXPIRED: "Damaged / Expired",
  INTERNAL_USE: "Internal Use",
  OTHER: "Other",
};

const statusLabels = {
  DRAFT: "Draft",
  PENDING_APPROVAL: "Pending Approval",
  CONFIRMED: "Confirmed",
  APPROVED: "Approved",
  REJECTED: "Rejected",
  CANCELLED: "Cancelled",
};

export default function StockIssues() {
  const { currentUser } = useAuth();
  const canManage = currentUser?.permissions?.includes("STOCK_ISSUE_MANAGE");
  const canApprove = currentUser?.permissions?.includes("STOCK_ISSUE_APPROVE");
  const [issues, setIssues] = useState([]);
  const [products, setProducts] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [showModal, setShowModal] = useState(false);
  const [search, setSearch] = useUrlSearch();
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [expanded, setExpanded] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [rejectTarget, setRejectTarget] = useState(null);
  const [rejectionReason, setRejectionReason] = useState("");
  const [acting, setActing] = useState(false);

  const refresh = useCallback(async () => {
    const results = await Promise.allSettled([
      listStockIssues(),
      listProducts(),
      listWarehouses(),
      listInventory(),
    ]);
    const [issuesResult, productsResult, warehousesResult, inventoryResult] = results;
    const failures = [];

    if (issuesResult.status === "fulfilled") {
      setIssues(issuesResult.value.map((issue) => ({
        ...issue,
        displayId: issue.code,
        date: issue.issue_date,
        type: issue.issue_type,
        items: issue.lines.map((line) => ({
          productId: line.product_id,
          productName: line.product_name,
          sku: line.sku,
          quantity: Number(line.quantity),
        })),
      })));
    } else failures.push(`issues: ${getApiErrorMessage(issuesResult.reason, "could not load")}`);

    if (productsResult.status === "fulfilled") setProducts(productsResult.value);
    else failures.push(`products: ${getApiErrorMessage(productsResult.reason, "could not load")}`);

    if (warehousesResult.status === "fulfilled") setWarehouses(warehousesResult.value);
    else failures.push(`warehouses: ${getApiErrorMessage(warehousesResult.reason, "could not load")}`);

    if (inventoryResult.status === "fulfilled") {
      setInventory(inventoryResult.value.map((balance) => ({
        productId: balance.product_id,
        warehouseId: String(balance.warehouse_id),
        quantity: Number(balance.quantity),
      })));
    } else failures.push(`inventory: ${getApiErrorMessage(inventoryResult.reason, "could not load")}`);

    setError(failures.length ? `Some Stock Issue data could not load (${failures.join("; ")}).` : "");
  }, []);

  useEffect(() => {
    refresh()
      .catch((loadError) => setError(getApiErrorMessage(loadError, "Unable to load stock issues.")))
      .finally(() => setLoading(false));
  }, [refresh]);

  const filtered = useMemo(() => issues.filter((issue) => {
    const matchesSearch = [
      issue.displayId,
      issue.reason,
      issue.note,
      issue.created_by_name,
      ...issue.items.flatMap((line) => [line.productName, line.sku]),
    ].join(" ").toLowerCase().includes(search.trim().toLowerCase());
    return matchesSearch
      && (statusFilter === "ALL" || issue.status === statusFilter)
      && (typeFilter === "ALL" || issue.type === typeFilter);
  }), [issues, search, statusFilter, typeFilter]);

  const pendingIssues = issues.filter((issue) => issue.status === "PENDING_APPROVAL");

  const saveAndSubmit = async (form) => {
    let issue = form.existing;
    const data = {
      issue_type: form.type,
      issue_date: form.date,
      reason: form.reason || null,
      note: form.note || null,
      lines: form.items.map((item) => ({ product_id: item.productId, quantity: item.quantity })),
    };

    try {
      issue = issue
        ? await updateStockIssue(issue.id, data)
        : await createStockIssue(data);
      await form.uploadPhotos(issue.id);

      if (form.type === "SALE") {
        await confirmStockIssue(issue.id);
        setNotice(`${issue.code} confirmed. Inventory has been reduced.`);
      } else {
        await submitStockIssue(issue.id);
        setNotice(`${issue.code} submitted. It is waiting for Manager approval.`);
      }

      await refresh();
      setError("");
      setShowModal(false);
      return { success: true };
    } catch (saveError) {
      refresh().catch(() => {});
      return {
        error: getApiErrorMessage(saveError, "Unable to save the stock issue."),
        issue,
      };
    }
  };

  const performIssueAction = async (issue, action) => {
    if (action === "confirm" && needsPhoto(issue)) {
      setExpanded(issue.id);
      setError(`${issue.displayId}: attach at least one evidence photo before submitting for approval.`);
      return;
    }
    const prompts = {
      confirm: `Confirm ${issue.displayId}? Inventory will be reduced.`,
      submit: `Submit ${issue.displayId} for Manager approval? Inventory will not change yet.`,
      cancel: `Cancel draft ${issue.displayId}?`,
    };
    if (!window.confirm(prompts[action])) return;

    try {
      if (action === "confirm") await confirmStockIssue(issue.id);
      if (action === "submit") await submitStockIssue(issue.id);
      if (action === "cancel") await cancelStockIssue(issue.id);
      await refresh();
      setError("");
      setNotice(action === "submit"
        ? `${issue.displayId} submitted. It is waiting for Manager approval.`
        : action === "confirm"
          ? `${issue.displayId} confirmed. Inventory has been reduced.`
          : `${issue.displayId} cancelled.`);
    } catch (actionError) {
      setError(getApiErrorMessage(actionError, `Unable to ${action} the stock issue.`));
    }
  };

  const approveIssue = async (issue) => {
    if (!window.confirm(`Approve ${issue.displayId}? Inventory will be reduced.`)) return;
    setActing(true);
    try {
      await approveStockIssue(issue.id);
      await refresh();
      setNotice(`${issue.displayId} approved. Inventory has been reduced.`);
      setError("");
      setExpanded(null);
    } catch (approvalError) {
      setError(getApiErrorMessage(approvalError, "Unable to approve this stock issue."));
    } finally {
      setActing(false);
    }
  };

  const rejectIssue = async (event) => {
    event.preventDefault();
    if (!rejectTarget || rejectionReason.trim().length < 3) return;
    setActing(true);
    try {
      await rejectStockIssue(rejectTarget.id, rejectionReason.trim());
      await refresh();
      setNotice(`${rejectTarget.displayId} rejected. Inventory was not changed.`);
      setError("");
      setExpanded(null);
      setRejectTarget(null);
      setRejectionReason("");
    } catch (rejectError) {
      setError(getApiErrorMessage(rejectError, "Unable to reject this stock issue."));
    } finally {
      setActing(false);
    }
  };

  const drafts = issues.filter((issue) => issue.status === "DRAFT").length;
  const confirmed = issues.filter((issue) => issue.status === "CONFIRMED").length;

  return (
    <div className="mx-auto max-w-[1500px] space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs text-slate-400">Inventory Operations / Stock Issues</p>
          <h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Stock Issues</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Sale issues confirm immediately; other types wait for Manager approval.</p>
        </div>
        {canManage && <button onClick={() => { setNotice(""); setShowModal(true); }} className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white"><Plus size={18} />Create Stock Issue</button>}
      </div>

      {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">{notice}</p>}
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
      {currentUser?.role === "MGR" && !canApprove && (
        <p role="status" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
          This Manager account does not have stock issue approval permission yet. Apply the latest backend migrations, then sign out and sign in again.
        </p>
      )}

      <div className="grid gap-4 sm:grid-cols-4">
        {[["Total Issues", issues.length, ClipboardList], ["Pending Approval", pendingIssues.length, AlertTriangle], ["Confirmed", confirmed, CheckCircle2], ["Drafts", drafts, Clock3]].map(([title, value, Icon]) => (
          <div key={title} className="rounded-xl border bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex justify-between text-sm text-slate-500 dark:text-slate-400">{title}<Icon size={18} /></div>
            <p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">{value}</p>
          </div>
        ))}
      </div>

      {canApprove && (
        <section className="overflow-hidden rounded-xl border bg-white dark:border-slate-800 dark:bg-slate-900">
          <div className="border-b p-4 dark:border-slate-800">
            <h2 className="font-semibold text-slate-800 dark:text-white">Pending Approvals</h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Review the products, quantities, reason, and evidence before deciding.</p>
          </div>
          {pendingIssues.length === 0 ? (
            <p className="p-6 text-sm text-slate-500 dark:text-slate-400">No stock issues are waiting for approval.</p>
          ) : (
            <div className="divide-y dark:divide-slate-800">
              {pendingIssues.map((issue) => (
                <article key={issue.id} className="p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-slate-800 dark:text-white">Issue #{issue.displayId}</p>
                      <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                        {typeLabels[issue.type]} · {warehouses.find((warehouse) => String(warehouse.id) === String(issue.warehouse_id))?.name || "Warehouse"} · {issue.created_by_name}
                      </p>
                    </div>
                    <button type="button" onClick={() => setExpanded(expanded === issue.id ? null : issue.id)} className="rounded-lg border px-3 py-2 text-sm dark:border-slate-700">
                      {expanded === issue.id ? "Hide details" : "Review details and evidence"}
                    </button>
                  </div>
                  {expanded === issue.id && (
                    <div className="mt-4 space-y-4 rounded-lg bg-slate-50 p-4 dark:bg-slate-800">
                      <p className="text-sm text-slate-700 dark:text-slate-200"><span className="font-semibold">Reason:</span> {issue.reason}</p>
                      <div className="overflow-x-auto">
                        <table className="w-full min-w-[420px] text-left text-sm">
                          <thead><tr className="text-slate-500"><th className="py-2">Product</th><th className="py-2">SKU</th><th className="py-2">Quantity</th></tr></thead>
                          <tbody>{issue.items.map((line) => <tr key={line.productId} className="border-t dark:border-slate-700"><td className="py-2">{line.productName}</td><td className="py-2">{line.sku}</td><td className="py-2">{line.quantity}</td></tr>)}</tbody>
                        </table>
                      </div>
                      <IssuePhotos issue={issue} canEdit={false} onChanged={() => refresh().catch((loadError) => setError(getApiErrorMessage(loadError, "Unable to load evidence photos.")))} />
                      <div className="flex justify-end gap-2">
                        <button type="button" disabled={acting} onClick={() => { setRejectTarget(issue); setRejectionReason(""); }} className="rounded-lg border border-red-200 px-4 py-2 text-sm font-medium text-red-700 disabled:opacity-50">Reject</button>
                        <button type="button" disabled={acting} onClick={() => approveIssue(issue)} className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">Approve</button>
                      </div>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      <section className="overflow-hidden rounded-xl border bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap gap-3 border-b p-4 dark:border-slate-800">
          <div className="relative min-w-[220px] flex-1"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search issue or product…" className="w-full rounded-lg border py-2.5 pl-9 dark:border-slate-700 dark:bg-slate-800" /></div>
          <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="rounded-lg border px-3 dark:border-slate-700 dark:bg-slate-800">
            <option value="ALL">All statuses</option>
            {Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
          <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)} className="rounded-lg border px-3 dark:border-slate-700 dark:bg-slate-800">
            <option value="ALL">All issue types</option>
            {Object.entries(typeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr>{["Issue", "Date", "Warehouse", "Type", "Lines / Qty", "Status", "Actions"].map((title) => <th key={title} className="px-5 py-4">{title}</th>)}</tr></thead>
            <tbody className="divide-y dark:divide-slate-800">
              {filtered.map((issue) => (
                <Fragment key={issue.id}>
                  <tr>
                    <td className="px-5 py-4 font-semibold">{issue.displayId}</td>
                    <td className="px-5 py-4">{issue.date}</td>
                    <td className="px-5 py-4">{warehouses.find((warehouse) => String(warehouse.id) === String(issue.warehouse_id))?.name || "Warehouse"}</td>
                    <td className="px-5 py-4">{typeLabels[issue.type] || issue.type}</td>
                    <td className="px-5 py-4">{issue.items.length} / {issue.total_quantity}</td>
                    <td className="px-5 py-4">{statusLabels[issue.status] || issue.status}</td>
                    <td className="px-5 py-4 text-right">
                      <button type="button" onClick={() => setExpanded(expanded === issue.id ? null : issue.id)} aria-label={`View ${issue.displayId}`} className="rounded p-2"><Eye size={16} /></button>
                      {canManage && issue.status === "DRAFT" && <>
                        {issue.type === "SALE"
                          ? <button type="button" onClick={() => performIssueAction(issue, "confirm")} className="px-2 text-emerald-700">Confirm</button>
                          : <button type="button" onClick={() => performIssueAction(issue, "submit")} disabled={needsPhoto(issue)} title={needsPhoto(issue) ? "Add evidence before submitting" : undefined} className="px-2 text-emerald-700 disabled:cursor-not-allowed disabled:opacity-40">Submit</button>}
                        <button type="button" title="Cancel draft" onClick={() => performIssueAction(issue, "cancel")} className="rounded p-2 text-rose-600"><XCircle size={16} /></button>
                      </>}
                    </td>
                  </tr>
                  {expanded === issue.id && (
                    <tr><td colSpan="7" className="space-y-4 bg-slate-50 px-5 py-4 dark:bg-slate-800">
                      <div>
                        {issue.reason && <p className="mb-2"><span className="font-medium">Reason:</span> {issue.reason}</p>}
                        {issue.rejection_reason && <p className="mb-2 text-red-700"><span className="font-medium">Rejection reason:</span> {issue.rejection_reason}</p>}
                        {issue.items.map((line) => <p key={line.productId} className="mt-1">{line.productName} ({line.sku}): {line.quantity}</p>)}
                      </div>
                      <IssuePhotos issue={issue} canEdit={canManage} onChanged={() => refresh().catch((loadError) => setError(getApiErrorMessage(loadError, "Unable to load evidence photos.")))} />
                    </td></tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
          {loading && <p className="p-8 text-center text-slate-400">Loading issues…</p>}
          {!loading && !filtered.length && <p className="p-8 text-center text-slate-400">No stock issues found.</p>}
        </div>
      </section>

      {showModal && <StockIssueModal products={products} warehouses={warehouses} inventory={inventory} onClose={() => setShowModal(false)} onSave={saveAndSubmit} />}

      {rejectTarget && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/50 p-4">
          <form onSubmit={rejectIssue} className="w-full max-w-lg space-y-4 rounded-xl bg-white p-5 shadow-xl dark:bg-slate-900">
            <div><h2 className="text-lg font-bold text-slate-800 dark:text-white">Reject {rejectTarget.displayId}</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Enter a reason. Rejected issues do not change inventory.</p></div>
            <textarea autoFocus required minLength={3} maxLength={300} value={rejectionReason} onChange={(event) => setRejectionReason(event.target.value)} placeholder="Rejection reason" rows={3} className="w-full rounded-lg border px-3 py-2 dark:border-slate-700 dark:bg-slate-800" />
            <div className="flex justify-end gap-2"><button type="button" disabled={acting} onClick={() => setRejectTarget(null)} className="rounded-lg border px-4 py-2 text-sm dark:border-slate-700">Cancel</button><button type="submit" disabled={acting || rejectionReason.trim().length < 3} className="rounded-lg bg-red-700 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">{acting ? "Rejecting…" : "Confirm Rejection"}</button></div>
          </form>
        </div>
      )}
    </div>
  );
}
