import api from "./api";

const LIMIT = 5;
const withQuery = (path, value) => `${path}?q=${encodeURIComponent(value)}`;

// Document numbers: GR-000012, SI-..., SC-..., SA-... (also "gr12", "GR 12").
const DOCUMENTS = {
  GR: { label: "Goods receipt", path: "/goods-receipts", permission: "GOODS_RECEIPT_MANAGE" },
  SI: { label: "Stock issue", path: "/stock-issues", permission: "STOCK_ISSUE_MANAGE" },
  SC: { label: "Stock count", path: "/stock-counts", permission: "STOCK_COUNT_MANAGE" },
  SA: { label: "Stock adjustment", path: "/stock-adjustments", permission: "STOCK_ADJUST" },
};
const DOCUMENT_CODE = /^(GR|SI|SC|SA)[-\s]?(\d{1,6})$/i;

// Same pages and permissions as the sidebar and App.jsx routes.
const PAGES = [
  { label: "Dashboard", path: "/" },
  { label: "Manage Inventory", path: "/inventory", permission: "INVENTORY_VIEW" },
  { label: "Products", path: "/products", permission: "MASTER_DATA_MANAGE" },
  { label: "Product Categories", path: "/products/categories", permission: "MASTER_DATA_MANAGE" },
  { label: "Suppliers", path: "/suppliers", permission: "MASTER_DATA_MANAGE" },
  { label: "Warehouses", path: "/warehouses", permission: "MASTER_DATA_MANAGE" },
  { label: "Goods Receipts", path: "/goods-receipts", permission: "GOODS_RECEIPT_MANAGE" },
  { label: "Stock Issues", path: "/stock-issues", permission: "STOCK_ISSUE_MANAGE" },
  { label: "Stock Counts", path: "/stock-counts", permission: "STOCK_COUNT_MANAGE" },
  { label: "Stock Adjustments", path: "/stock-adjustments", permission: "STOCK_ADJUST" },
  { label: "Reports", path: "/reports", permission: "REPORT_VIEW" },
  { label: "Users", path: "/users", permission: "USER_MANAGE" },
  { label: "Audit Logs", path: "/audit-logs", permission: "AUDIT_LOG_VIEW" },
  { label: "Change Password", path: "/change-password" },
];

/** Results that need no request: a document number typed in full, and page names. */
export function localResults(term, permissions) {
  const can = (permission) => !permission || permissions.includes(permission);
  const groups = [];

  const match = term.match(DOCUMENT_CODE);
  if (match) {
    const prefix = match[1].toUpperCase();
    const code = `${prefix}-${match[2].padStart(6, "0")}`;
    const document = DOCUMENTS[prefix];
    const items = [];
    if (can(document.permission)) {
      items.push({ key: `doc-${code}`, label: `Open ${code}`, detail: document.label, path: withQuery(document.path, code) });
    }
    // A manager cannot open counts, but finds the adjustment made from a count.
    if (prefix === "SC" && can("STOCK_ADJUST")) {
      items.push({ key: `adj-${code}`, label: `Adjustments of ${code}`, detail: "Stock adjustment", path: withQuery("/stock-adjustments", code) });
    }
    if (items.length) groups.push({ title: "Documents", items });
  }

  const lower = term.toLowerCase();
  const pages = PAGES.filter((page) => can(page.permission) && page.label.toLowerCase().includes(lower));
  if (pages.length) {
    groups.push({ title: "Pages", items: pages.map((page) => ({ key: `page-${page.path}`, label: page.label, detail: "Go to page", path: page.path })) });
  }
  return groups;
}

/** Search the backend lists the user may see. A failing list is skipped, not fatal. */
export async function remoteResults(term, permissions, signal) {
  const params = { search: term, page: 1, limit: LIMIT };
  const requests = [];

  if (permissions.includes("INVENTORY_VIEW")) {
    requests.push(api.get("/inventory", { params, signal }).then((r) => ({
      title: "Products",
      items: r.data.items.map((item) => ({
        key: `product-${item.product_id}`,
        label: item.name,
        detail: `${item.sku} · ${Number(item.quantity)} ${item.base_unit} in stock`,
        path: withQuery("/inventory", item.sku),
      })),
    })));
  }
  if (permissions.includes("MASTER_DATA_MANAGE")) {
    requests.push(api.get("/suppliers", { params, signal }).then((r) => ({
      title: "Suppliers",
      items: r.data.items.map((supplier) => ({
        key: `supplier-${supplier.id}`,
        label: supplier.name,
        detail: supplier.contact_person || "Supplier",
        path: withQuery("/suppliers", supplier.name),
      })),
    })));
  }
  if (permissions.includes("USER_MANAGE")) {
    requests.push(api.get("/users", { params, signal }).then((r) => ({
      title: "Users",
      items: r.data.items.map((user) => ({
        key: `user-${user.id}`,
        label: user.full_name,
        detail: `${user.username} · ${user.role}`,
        path: withQuery("/users", user.username),
      })),
    })));
  }

  const settled = await Promise.allSettled(requests);
  return settled.filter((result) => result.status === "fulfilled" && result.value.items.length).map((result) => result.value);
}