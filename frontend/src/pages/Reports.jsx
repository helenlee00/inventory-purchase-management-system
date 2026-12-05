import { useMemo, useState } from "react";
import { Download, FileBarChart, Search } from "lucide-react";
import { getMockProducts } from "../services/mockCatalog";
import { getMockInventory, getMockMovements } from "../services/mockInventory";
import { getMockWarehouses } from "../services/mockWarehouses";
import { getMockSuppliers } from "../services/mockSuppliers";
import { initialGoodsReceipts } from "../data/goodsReceipts";

const reportTypes = [
  { id: "inventory", label: "Inventory by Product" },
  { id: "movements", label: "Stock Movements" },
  { id: "sales", label: "Sales Quantity" },
  { id: "receipts", label: "Goods Receipts by Supplier" },
];

function readReceipts() {
  try {
    return JSON.parse(window.localStorage.getItem("goodsReceipts")) || initialGoodsReceipts;
  } catch {
    return initialGoodsReceipts;
  }
}

function Reports() {
  const [products] = useState(() => getMockProducts());
  const [inventory] = useState(() => getMockInventory());
  const [movements] = useState(() => getMockMovements());
  const [warehouses] = useState(() => getMockWarehouses());
  const [suppliers] = useState(() => getMockSuppliers());
  const [receipts] = useState(readReceipts);
  const [reportType, setReportType] = useState("inventory");
  const [warehouseId, setWarehouseId] = useState("ALL");
  const [supplierFilter, setSupplierFilter] = useState("ALL");
  const [category, setCategory] = useState("ALL");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [groupBy, setGroupBy] = useState("DAY");
  const [search, setSearch] = useState("");

  const categories = [...new Set(products.map((product) => product.category).filter(Boolean))].sort();
  const rows = useMemo(() => {
    const dateMatches = (date) => (!dateFrom || date >= dateFrom) && (!dateTo || date <= dateTo);
    const currentByKey = new Map(inventory.map((item) => [`${item.productId}:${item.warehouseId}`, Number(item.quantity)]));

    if (reportType === "inventory") return inventory
      .filter((item) => warehouseId === "ALL" || item.warehouseId === warehouseId)
      .map((item) => {
        const product = products.find((record) => Number(record.id) === Number(item.productId));
        const warehouse = warehouses.find((record) => record.id === item.warehouseId);
        return { product: product?.name || "Unknown product", sku: product?.sku || "—", category: product?.category || "—", warehouse: warehouse?.name || item.warehouseId, quantity: Number(item.quantity), minimum: Number(product?.minimumStock ?? 0), status: item.quantity === 0 ? "Out of Stock" : item.quantity < Number(product?.minimumStock ?? 0) ? "Low Stock" : "In Stock" };
      })
      .filter((row) => category === "ALL" || row.category === category);

    if (reportType === "movements") return movements
      .filter((movement) => dateMatches(movement.date) && (warehouseId === "ALL" || movement.warehouseId === warehouseId))
      .map((movement) => {
        const product = products.find((record) => Number(record.id) === Number(movement.productId));
        const warehouse = warehouses.find((record) => record.id === movement.warehouseId);
        const change = Number(movement.quantityChange);
        return { date: movement.date, reference: movement.reference || "—", type: movement.type === "GOODS_RECEIPT" ? "Goods Receipt" : movement.type === "STOCK_ADJUSTMENT" ? "Stock Adjustment" : `Stock Issue${movement.issueType ? ` · ${movement.issueType}` : ""}`, product: product?.name || "Unknown product", sku: product?.sku || "—", warehouse: warehouse?.name || movement.warehouseId, quantityIn: Math.max(0, change), quantityOut: Math.max(0, -change), currentBalance: currentByKey.get(`${movement.productId}:${movement.warehouseId}`) ?? 0, reason: movement.note || "—" };
      });

    if (reportType === "sales") {
      const sales = movements.filter((movement) => {
        const isSale = movement.issueType === "SALE" || (movement.type === "STOCK_ISSUE" && !movement.issueType && /sale/i.test(movement.note || ""));
        return isSale && dateMatches(movement.date) && (warehouseId === "ALL" || movement.warehouseId === warehouseId);
      });
      const grouped = new Map();
      sales.forEach((movement) => {
        let period = movement.date;
        if (groupBy === "MONTH") period = movement.date.slice(0, 7);
        if (groupBy === "WEEK") {
          const day = new Date(`${movement.date}T00:00:00Z`);
          const weekday = (day.getUTCDay() + 6) % 7;
          day.setUTCDate(day.getUTCDate() - weekday);
          period = day.toISOString().slice(0, 10);
        }
        const product = products.find((record) => Number(record.id) === Number(movement.productId));
        const key = `${period}:${movement.productId}`;
        const current = grouped.get(key) || { period, product: product?.name || "Unknown product", sku: product?.sku || "—", quantity: 0 };
        current.quantity += Math.abs(Number(movement.quantityChange));
        grouped.set(key, current);
      });
      return [...grouped.values()].sort((a, b) => b.period.localeCompare(a.period) || a.product.localeCompare(b.product));
    }

    return receipts
      .filter((receipt) => receipt.status === "CONFIRMED" && dateMatches(receipt.date) && (warehouseId === "ALL" || receipt.warehouseId === warehouseId) && (supplierFilter === "ALL" || receipt.supplier === supplierFilter))
      .map((receipt) => ({ date: receipt.date, reference: receipt.id, supplier: receipt.supplier, warehouse: warehouses.find((item) => item.id === receipt.warehouseId)?.name || receipt.warehouseId, lines: receipt.items.length, totalQuantity: receipt.items.reduce((sum, item) => sum + Number(item.quantity), 0), products: receipt.items.map((item) => item.productName).join(", ") }));
  }, [reportType, inventory, products, warehouses, warehouseId, supplierFilter, category, movements, dateFrom, dateTo, groupBy, receipts]);

  const filteredRows = rows.filter((row) => Object.values(row).join(" ").toLowerCase().includes(search.trim().toLowerCase()));
  const downloadCsv = () => {
    if (!filteredRows.length) return;
    const headers = Object.keys(filteredRows[0]);
    const csv = [headers, ...filteredRows.map((row) => headers.map((header) => row[header]))]
      .map((line) => line.map((value) => `"${String(value ?? "").replace(/"/g, '""')}"`).join(","))
      .join("\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8;" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `stockflow-${reportType}-report.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const showDates = reportType !== "inventory";
  const columns = filteredRows.length ? Object.keys(filteredRows[0]) : reportType === "inventory"
    ? ["product", "sku", "category", "warehouse", "quantity", "minimum", "status"]
    : reportType === "movements"
      ? ["date", "reference", "type", "product", "sku", "warehouse", "quantityIn", "quantityOut", "currentBalance", "reason"]
      : reportType === "sales"
        ? ["period", "product", "sku", "quantity"]
        : ["date", "reference", "supplier", "warehouse", "lines", "totalQuantity", "products"];

  return <div className="mx-auto max-w-[1600px] space-y-6">
    <div><div className="flex items-center gap-2 text-xs text-slate-400"><span>Administration</span><span>/</span><span className="text-emerald-700 dark:text-emerald-400">Reports</span></div><h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">Reports</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Review stock, movement, sales quantity, and receipt records.</p></div>
    <div className="flex flex-wrap gap-2">{reportTypes.map((report) => <button key={report.id} onClick={() => setReportType(report.id)} className={`rounded-lg px-4 py-2.5 text-sm font-medium ${reportType === report.id ? "bg-emerald-700 text-white" : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"}`}>{report.label}</button>)}</div>
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div className="space-y-3 border-b border-slate-100 p-4 dark:border-slate-800"><div className="flex flex-wrap items-center justify-between gap-3"><h2 className="inline-flex items-center gap-2 font-semibold text-slate-800 dark:text-white"><FileBarChart size={18} className="text-emerald-700" />{reportTypes.find((report) => report.id === reportType)?.label}</h2><button disabled={!filteredRows.length} onClick={downloadCsv} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-600 hover:bg-slate-50 disabled:opacity-40 dark:border-slate-700 dark:text-slate-300"><Download size={16} />Export CSV</button></div>
        <div className="flex flex-wrap items-center gap-2"><div className="relative min-w-[230px] flex-1"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search report results..." className="w-full rounded-lg border border-slate-200 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></div><select value={warehouseId} onChange={(event) => setWarehouseId(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All warehouses</option>{warehouses.map((warehouse) => <option key={warehouse.id} value={warehouse.id}>{warehouse.name}</option>)}</select>{reportType === "receipts" && <select value={supplierFilter} onChange={(event) => setSupplierFilter(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All suppliers</option>{suppliers.map((supplier) => <option key={supplier.id} value={supplier.name}>{supplier.name}</option>)}</select>}{reportType === "inventory" && <select value={category} onChange={(event) => setCategory(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="ALL">All categories</option>{categories.map((item) => <option key={item} value={item}>{item}</option>)}</select>}{showDates && <><label className="text-xs text-slate-500">From<input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} className="ml-2 rounded-lg border border-slate-200 px-2 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></label><label className="text-xs text-slate-500">To<input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} className="ml-2 rounded-lg border border-slate-200 px-2 py-2 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white" /></label></>}{reportType === "sales" && <select value={groupBy} onChange={(event) => setGroupBy(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-800 dark:text-white"><option value="DAY">Group by day</option><option value="WEEK">Group by week</option><option value="MONTH">Group by month</option></select>}</div>
      </div>
      {reportType === "movements" && <p className="border-b border-slate-100 bg-blue-50/50 px-4 py-2.5 text-xs text-blue-800 dark:border-slate-800 dark:bg-blue-900/10 dark:text-blue-200">Current Balance shows today’s stored balance. Historical opening/closing balances are unavailable in the current mock data.</p>}
      <div className="overflow-x-auto"><table className="w-full min-w-[850px] text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400"><tr>{columns.map((column) => <th key={column} className="whitespace-nowrap px-4 py-3">{column.replace(/([A-Z])/g, " $1")}</th>)}</tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">{filteredRows.length === 0 ? <tr><td colSpan={columns.length} className="px-5 py-12 text-center text-slate-400">No data matches the selected filters.</td></tr> : filteredRows.map((row, index) => <tr key={`${row.reference || row.period || row.sku}-${index}`} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">{columns.map((column) => <td key={column} className="max-w-[300px] px-4 py-3 text-slate-600 dark:text-slate-300">{row[column] ?? "—"}</td>)}</tr>)}</tbody></table></div>
      <div className="border-t border-slate-100 px-4 py-3 text-xs text-slate-400 dark:border-slate-800">{filteredRows.length} rows · Data is from local demo records</div>
    </section>
  </div>;
}

export default Reports;
