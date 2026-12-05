
import { useState } from "react";
import {
  Package,
  AlertTriangle,
  Warehouse,
  PackageX,
  ArrowDownToLine,
  ArrowUpFromLine,
  ClipboardList,
  RefreshCw,
  Clock,
  ArrowRight,
  Boxes,
  PackagePlus,
  ClipboardCheck,
  SlidersHorizontal,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { getMockProducts } from "../services/mockCatalog";
import { getMockInventory, getMockMovements } from "../services/mockInventory";
import { getMockWarehouses } from "../services/mockWarehouses";
import { initialGoodsReceipts } from "../data/goodsReceipts";

const TODAY = new Date().toISOString().slice(0, 10);

function readReceipts() {
  try {
    return JSON.parse(window.localStorage.getItem("goodsReceipts")) || initialGoodsReceipts;
  } catch {
    return initialGoodsReceipts;
  }
}

function getQuantity(items, productId) {
  return items.filter((item) => Number(item.productId) === Number(productId))
    .reduce((total, item) => total + Number(item.quantity), 0);
}

function getWarehouseName(warehouses, warehouseId) {
  return warehouses.find((warehouse) => warehouse.id === warehouseId)?.name || warehouseId;
}

function SectionHeader({ title, description, action }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 className="font-semibold text-slate-800 dark:text-white">
          {title}
        </h2>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          {description}
        </p>
      </div>
      {action}
    </div>
  );
}

function EmptyState({ icon: Icon, title, description }) {
  return (
    <div className="flex flex-col items-center justify-center py-10 text-center">
      <div className="rounded-full bg-slate-100 p-4 dark:bg-slate-800">
        <Icon size={25} className="text-slate-400" />
      </div>
      <p className="mt-3 text-sm font-medium text-slate-700 dark:text-slate-200">
        {title}
      </p>
      <p className="mt-1 max-w-sm text-xs text-slate-500 dark:text-slate-400">
        {description}
      </p>
    </div>
  );
}

function Dashboard() {
  const { currentUser } = useAuth();
  const [products] = useState(() => getMockProducts());
  const [inventory] = useState(() => getMockInventory());
  const [movements] = useState(() => getMockMovements());
  const [warehouses] = useState(() => getMockWarehouses());
  const [receipts] = useState(readReceipts);

  const productsWithStock = products.map((product) => ({
    ...product,
    quantity: getQuantity(inventory, product.id),
    minimumStock: Number(product.minimumStock ?? 10),
  }));
  const lowStockProducts = productsWithStock.filter((product) =>
    product.status === "Active" && product.quantity > 0 && product.quantity < product.minimumStock
  );
  const outOfStockProducts = productsWithStock.filter((product) =>
    product.status === "Active" && product.quantity === 0
  );
  const todaySales = movements.filter((movement) =>
    movement.date === TODAY && (movement.issueType === "SALE" || (movement.type === "STOCK_ISSUE" && /sale/i.test(movement.note || "")))
  ).reduce((total, movement) => total + Math.abs(Number(movement.quantityChange)), 0);
  const stats = [
    { title: "Total Products", value: products.length, description: "Registered products", icon: Package, iconStyle: "bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-400" },
    { title: "Low Stock Items", value: lowStockProducts.length, description: "Below minimum stock", icon: AlertTriangle, iconStyle: "bg-amber-50 text-amber-600 dark:bg-amber-900/30 dark:text-amber-400" },
    { title: "Out of Stock", value: outOfStockProducts.length, description: "Active products with zero stock", icon: PackageX, iconStyle: "bg-red-50 text-red-600 dark:bg-red-900/30 dark:text-red-400" },
    { title: "Today's Sales Qty", value: todaySales, description: "Confirmed sale issue quantities", icon: ArrowUpFromLine, iconStyle: "bg-purple-50 text-purple-600 dark:bg-purple-900/30 dark:text-purple-400" },
    { title: "Total Warehouses", value: warehouses.length, description: "Registered warehouses", icon: Warehouse, iconStyle: "bg-green-50 text-green-600 dark:bg-green-900/30 dark:text-green-400" },
  ];
  const recentReceipts = receipts.filter((receipt) => receipt.status === "CONFIRMED")
    .sort((a, b) => String(b.date).localeCompare(String(a.date))).slice(0, 5);
  const recentMovements = [...movements].sort((a, b) => String(b.date).localeCompare(String(a.date)) || Number(b.id) - Number(a.id)).slice(0, 5);

  const can = (permission) => currentUser?.permissions?.includes(permission);
  const quickActions = [
    ...(can("MASTER_DATA_MANAGE") ? [{ title: "Products", description: "View product catalog", path: "/products", icon: Package, style: "bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-400" }] : []),
    ...(can("GOODS_RECEIPT_MANAGE") ? [{ title: "Goods Receipts", description: "Record incoming stock", path: "/goods-receipts", icon: PackagePlus, style: "bg-green-50 text-green-600 dark:bg-green-900/30 dark:text-green-400" }] : []),
    ...(can("INVENTORY_VIEW") ? [{ title: "Inventory", description: "Check current stock", path: "/inventory", icon: ClipboardList, style: "bg-purple-50 text-purple-600 dark:bg-purple-900/30 dark:text-purple-400" }] : []),
    ...(can("STOCK_ISSUE_MANAGE") ? [{ title: "Stock Issues", description: "Record stock outflow", path: "/stock-issues", icon: ArrowUpFromLine, style: "bg-orange-50 text-orange-600 dark:bg-orange-900/30 dark:text-orange-400" }] : []),
    ...(can("STOCK_COUNT_MANAGE") ? [{ title: "Stock Counts", description: "Record physical quantities", path: "/stock-counts", icon: ClipboardCheck, style: "bg-cyan-50 text-cyan-700 dark:bg-cyan-900/30 dark:text-cyan-400" }] : []),
    ...(can("STOCK_ADJUST") ? [{ title: "Stock Adjustments", description: "Reconcile submitted counts", path: "/stock-adjustments", icon: SlidersHorizontal, style: "bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400" }] : []),
  ];

  return (
    <div className="mx-auto max-w-[1500px] space-y-7">
      {/* Page heading */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 dark:text-white">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Overview of your inventory and warehouse operations.
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-500 dark:border-slate-700 dark:bg-slate-900">
          <Clock size={16} />
          {new Date(`${TODAY}T00:00:00`).toLocaleDateString("en-GB", {
            day: "2-digit",
            month: "short",
            year: "numeric",
          })}
        </div>
      </div>

      {/* Data connection notice */}
      <div className="flex items-start gap-3 rounded-lg border border-blue-200 bg-blue-50 p-4 dark:border-blue-900 dark:bg-blue-900/20">
        <RefreshCw
          size={18}
          className="mt-0.5 shrink-0 text-blue-600 dark:text-blue-400"
        />
        <div>
          <p className="text-sm font-semibold text-blue-800 dark:text-blue-300">
            Local demo data
          </p>
          <p className="mt-1 text-xs leading-5 text-blue-700 dark:text-blue-400">
            This dashboard reads the browser's mock inventory, receipt, and movement records. Values are local to this browser until backend endpoints are available.
          </p>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-5">
        {stats.map((item) => {
          const Icon = item.icon;

          return (
            <div
              key={item.title}
              className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm text-slate-500 dark:text-slate-400">
                  {item.title}
                </p>
                <div className={`rounded-lg p-2 ${item.iconStyle}`}>
                  <Icon size={20} />
                </div>
              </div>

              <h2 className="mt-4 text-3xl font-bold text-slate-800 dark:text-white">
                {item.value}
              </h2>

              <p className="mt-2 text-xs text-slate-400">
                {item.description}
              </p>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <section className="rounded-xl border border-slate-200 bg-white p-6 xl:col-span-2 dark:border-slate-800 dark:bg-slate-900">
          <SectionHeader title="Inventory Overview" description="Product quantities across all warehouses" action={<Link to="/inventory" className="flex items-center gap-1 text-sm font-medium text-emerald-700">View inventory <ArrowRight size={15} /></Link>} />
          {productsWithStock.length ? <div className="mt-5 overflow-x-auto"><table className="w-full min-w-[500px] text-left text-sm"><thead className="text-xs uppercase text-slate-500"><tr><th className="py-3">Product</th><th className="py-3">SKU</th><th className="py-3">Quantity</th><th className="py-3">Minimum</th><th className="py-3">Status</th></tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-800">{[...productsWithStock].sort((a, b) => a.quantity - b.quantity).slice(0, 6).map((product) => { const status = product.quantity === 0 ? "Out of Stock" : product.quantity < product.minimumStock ? "Low Stock" : "In Stock"; return <tr key={product.id}><td className="py-3 font-medium text-slate-800 dark:text-white">{product.name}</td><td className="py-3 text-slate-500">{product.sku}</td><td className="py-3 font-semibold">{product.quantity}</td><td className="py-3 text-slate-500">{product.minimumStock}</td><td className="py-3"><span className={`rounded-full px-2.5 py-1 text-xs ${status === "Low Stock" ? "bg-amber-50 text-amber-700" : status === "Out of Stock" ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}`}>{status}</span></td></tr>; })}</tbody></table></div> : <EmptyState icon={Boxes} title="No product data" description="Create a product to start tracking inventory." />}
        </section>
        <section className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <SectionHeader title="Low Stock Alerts" description="Active products below minimum" />
          {lowStockProducts.length ? <div className="mt-5 space-y-3">{lowStockProducts.slice(0, 6).map((product) => <div key={product.id} className="flex items-center justify-between gap-3 rounded-lg bg-amber-50/70 p-3 dark:bg-amber-900/10"><div><p className="text-sm font-medium text-slate-800 dark:text-white">{product.name}</p><p className="text-xs text-slate-500">{product.sku}</p></div><p className="whitespace-nowrap text-sm font-semibold text-amber-700">{product.quantity} / {product.minimumStock}</p></div>)}</div> : <EmptyState icon={AlertTriangle} title="No low stock products" description="All active products are at or above their minimum stock level." />}
          <Link to="/inventory" className="mt-4 flex items-center justify-center gap-2 rounded-lg border border-slate-200 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800">View Inventory <ArrowRight size={16} /></Link>
        </section>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"><div className="border-b border-slate-200 p-6 dark:border-slate-800"><SectionHeader title="Recent Goods Receipts" description="Latest confirmed incoming stock" action={<Link to="/goods-receipts" className="flex items-center gap-1 text-sm font-medium text-green-700">View all <ArrowRight size={15} /></Link>} /></div>{recentReceipts.length ? <div className="divide-y divide-slate-100 dark:divide-slate-800">{recentReceipts.map((receipt) => <div key={receipt.id} className="flex items-center justify-between gap-3 px-6 py-4"><div><p className="text-sm font-semibold text-slate-800 dark:text-white">{receipt.id} · {receipt.supplier}</p><p className="mt-1 text-xs text-slate-500">{getWarehouseName(warehouses, receipt.warehouseId)} · {receipt.items.reduce((sum, item) => sum + Number(item.quantity), 0)} units</p></div><time className="text-xs text-slate-400">{receipt.date}</time></div>)}</div> : <EmptyState icon={ArrowDownToLine} title="No confirmed receipts" description="Confirmed goods receipts will appear here." />}</section>
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"><div className="border-b border-slate-200 p-6 dark:border-slate-800"><SectionHeader title="Recent Stock Movements" description="Latest inventory transactions" action={<Link to="/inventory" className="flex items-center gap-1 text-sm font-medium text-green-700">View all <ArrowRight size={15} /></Link>} /></div>{recentMovements.length ? <div className="divide-y divide-slate-100 dark:divide-slate-800">{recentMovements.map((movement) => { const product = products.find((item) => Number(item.id) === Number(movement.productId)); const increase = Number(movement.quantityChange) > 0; return <div key={movement.id} className="flex items-center justify-between gap-3 px-6 py-4"><div className="flex items-center gap-3"><span className={`rounded-lg p-2 ${increase ? "bg-emerald-50 text-emerald-700" : "bg-orange-50 text-orange-700"}`}>{increase ? <ArrowDownToLine size={17} /> : <ArrowUpFromLine size={17} />}</span><div><p className="text-sm font-semibold text-slate-800 dark:text-white">{product?.name || "Product"} · {movement.reference}</p><p className="mt-1 text-xs text-slate-500">{movement.type.replaceAll("_", " ")} · {getWarehouseName(warehouses, movement.warehouseId)}</p></div></div><span className={`whitespace-nowrap text-sm font-semibold ${increase ? "text-emerald-700" : "text-orange-700"}`}>{increase ? "+" : ""}{movement.quantityChange}</span></div>; })}</div> : <EmptyState icon={ArrowUpFromLine} title="No stock movements" description="Receipt, issue and adjustment activity will appear here." />}</section>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"><SectionHeader title="Quick Actions" description="Shortcuts available for your account" /><div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">{quickActions.map((action) => { const Icon = action.icon; return <Link key={action.path} to={action.path} className="flex items-center gap-3 rounded-lg border border-slate-200 p-4 transition hover:border-emerald-300 hover:bg-emerald-50/50 dark:border-slate-700 dark:hover:bg-emerald-900/10"><div className={`rounded-lg p-2 ${action.style}`}><Icon size={20} /></div><div><p className="text-sm font-semibold text-slate-800 dark:text-white">{action.title}</p><p className="text-xs text-slate-500 dark:text-slate-400">{action.description}</p></div></Link>; })}</div></section>
    </div>
  );
}

export default Dashboard;
