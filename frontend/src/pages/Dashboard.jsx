
import {
  Package,
  DollarSign,
  AlertTriangle,
  ShoppingCart,
  ArrowUpRight,
  ArrowDownRight,
} from "lucide-react";

const stats = [
  {
    title: "Total Products",
    value: "1,248",
    change: "+8.2%",
    positive: true,
    icon: Package,
  },
  {
    title: "Stock Value",
    value: "$84,250",
    change: "+5.4%",
    positive: true,
    icon: DollarSign,
  },
  {
    title: "Low Stock Items",
    value: "18",
    change: "+3 items",
    positive: false,
    icon: AlertTriangle,
  },
  {
    title: "Pending Orders",
    value: "12",
    change: "4 urgent",
    positive: false,
    icon: ShoppingCart,
  },
];

const orders = [
  { id: "PO-2026-001", supplier: "Global Supplies", date: "02 Dec 2026", amount: "$2,450", status: "Pending" },
  { id: "PO-2026-002", supplier: "Fresh Market Co.", date: "01 Dec 2026", amount: "$1,820", status: "Approved" },
  { id: "PO-2026-003", supplier: "Urban Wholesale", date: "30 Nov 2026", amount: "$3,200", status: "Received" },
  { id: "PO-2026-004", supplier: "Prime Distribution", date: "29 Nov 2026", amount: "$950", status: "Pending" },
];

function Dashboard() {
  return (
    <div className="mx-auto max-w-[1500px] space-y-7">

      {/* Page heading */}
      <div>
        <h1 className="text-2xl font-bold text-slate-800 dark:text-white">
          Dashboard
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Welcome back! Here's what's happening with your inventory.
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((item) => {
          const Icon = item.icon;

          return (
            <div
              key={item.title}
              className="rounded-xl border border-slate-200 bg-white p-5
                dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm text-slate-500 dark:text-slate-400">
                  {item.title}
                </p>
                <div className="rounded-lg bg-green-50 p-2 text-green-700
                  dark:bg-green-900/30 dark:text-green-400">
                  <Icon size={20} />
                </div>
              </div>

              <h2 className="mt-4 text-2xl font-bold text-slate-800 dark:text-white">
                {item.value}
              </h2>

              <div className="mt-2 flex items-center gap-1 text-xs">
                {item.positive ? (
                  <ArrowUpRight size={15} className="text-green-600" />
                ) : (
                  <ArrowDownRight size={15} className="text-orange-500" />
                )}
                <span className={item.positive ? "text-green-600" : "text-orange-500"}>
                  {item.change}
                </span>
                <span className="text-slate-400">from last month</span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Main content */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">

        {/* Inventory overview */}
        <section className="rounded-xl border border-slate-200 bg-white p-6
          xl:col-span-2 dark:border-slate-800 dark:bg-slate-900">

          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-semibold text-slate-800 dark:text-white">
                Inventory Overview
              </h2>
              <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
                Current stock status across all products
              </p>
            </div>
            <span className="rounded-lg bg-green-50 px-3 py-2 text-xs
              font-medium text-green-700 dark:bg-green-900/30 dark:text-green-400">
              This month
            </span>
          </div>

          <div className="mt-7 space-y-6">
            {[
              { label: "In Stock", count: "985 products", percent: 79, color: "bg-green-600" },
              { label: "Low Stock", count: "185 products", percent: 15, color: "bg-amber-500" },
              { label: "Out of Stock", count: "78 products", percent: 6, color: "bg-red-500" },
            ].map((item) => (
              <div key={item.label}>
                <div className="mb-2 flex justify-between text-sm">
                  <span className="font-medium text-slate-700 dark:text-slate-200">
                    {item.label}
                  </span>
                  <span className="text-slate-500 dark:text-slate-400">
                    {item.count} · {item.percent}%
                  </span>
                </div>

                <div className="h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className={`h-full rounded-full ${item.color}`}
                    style={{ width: `${item.percent}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Alerts */}
        <section className="rounded-xl border border-slate-200 bg-white p-6
          dark:border-slate-800 dark:bg-slate-900">

          <h2 className="font-semibold text-slate-800 dark:text-white">
            Attention Required
          </h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Items that need your attention
          </p>

          <div className="mt-5 space-y-4">
            <div className="flex items-start gap-3 rounded-lg bg-amber-50 p-4
              dark:bg-amber-900/20">
              <AlertTriangle className="mt-0.5 shrink-0 text-amber-600" size={19} />
              <div>
                <p className="text-sm font-semibold text-amber-800 dark:text-amber-400">
                  Low stock alert
                </p>
                <p className="mt-1 text-xs text-amber-700 dark:text-amber-300">
                  18 products are below their minimum stock level.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 rounded-lg bg-blue-50 p-4
              dark:bg-blue-900/20">
              <ShoppingCart className="mt-0.5 shrink-0 text-blue-600" size={19} />
              <div>
                <p className="text-sm font-semibold text-blue-800 dark:text-blue-400">
                  Pending approvals
                </p>
                <p className="mt-1 text-xs text-blue-700 dark:text-blue-300">
                  4 purchase orders require manager approval.
                </p>
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* Recent orders */}
      <section className="overflow-hidden rounded-xl border border-slate-200
        bg-white dark:border-slate-800 dark:bg-slate-900">

        <div className="flex items-center justify-between border-b
          border-slate-200 p-6 dark:border-slate-800">
          <div>
            <h2 className="font-semibold text-slate-800 dark:text-white">
              Recent Purchase Orders
            </h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Latest purchasing activities
            </p>
          </div>
          <a href="/purchase-orders" className="text-sm font-medium text-green-700
            hover:text-green-800 dark:text-green-400">
            View all
          </a>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500
              dark:bg-slate-800/60 dark:text-slate-400">
              <tr>
                <th className="px-6 py-4 font-medium">Order ID</th>
                <th className="px-6 py-4 font-medium">Supplier</th>
                <th className="px-6 py-4 font-medium">Date</th>
                <th className="px-6 py-4 font-medium">Amount</th>
                <th className="px-6 py-4 font-medium">Status</th>
              </tr>
            </thead>

            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {orders.map((order) => (
                <tr key={order.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/50">
                  <td className="whitespace-nowrap px-6 py-4 font-medium text-slate-800 dark:text-white">
                    {order.id}
                  </td>
                  <td className="whitespace-nowrap px-6 py-4 text-slate-600 dark:text-slate-300">
                    {order.supplier}
                  </td>
                  <td className="whitespace-nowrap px-6 py-4 text-slate-500 dark:text-slate-400">
                    {order.date}
                  </td>
                  <td className="whitespace-nowrap px-6 py-4 text-slate-700 dark:text-slate-200">
                    {order.amount}
                  </td>
                  <td className="whitespace-nowrap px-6 py-4">
                    <span className={`rounded-full px-3 py-1 text-xs font-medium ${
                      order.status === "Pending"
                        ? "bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400"
                        : order.status === "Approved"
                        ? "bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400"
                        : "bg-green-50 text-green-700 dark:bg-green-900/30 dark:text-green-400"
                    }`}>
                      {order.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

export default Dashboard;
