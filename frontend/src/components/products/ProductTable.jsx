
import { Eye, Pencil, Power, RotateCcw, Package } from "lucide-react";

function ProductTable({ products, onView, onEdit, onDelete, onReactivate }) {
  const getStockStatus = (product) => {
    if (product.stock === 0) {
      return {
        label: "Out of Stock",
        className: "bg-red-50 text-red-600 dark:bg-red-900/30 dark:text-red-400",
      };
    }

    if (product.stock < product.minimumStock) {
      return {
        label: "Low Stock",
        className: "bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400",
      };
    }

    return {
      label: "In Stock",
      className: "bg-green-50 text-green-700 dark:bg-green-900/30 dark:text-green-400",
    };
  };

  if (products.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-16 text-center">
        <Package size={38} className="text-slate-300" />
        <h3 className="mt-3 font-semibold text-slate-700 dark:text-white">
          No products found
        </h3>
        <p className="mt-1 text-sm text-slate-500">
          Try changing your search or filters.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[850px] text-left text-sm">
        <thead className="bg-slate-50 text-xs uppercase tracking-wide
          text-slate-500 dark:bg-slate-800/70 dark:text-slate-400">
          <tr>
            <th className="px-5 py-4 font-semibold">Product</th>
            <th className="px-5 py-4 font-semibold">SKU</th>
            <th className="px-5 py-4 font-semibold">Category</th>
            <th className="px-5 py-4 font-semibold">Supplier</th>
            <th className="px-5 py-4 font-semibold">Price</th>
            <th className="px-5 py-4 font-semibold">Stock</th>
            <th className="px-5 py-4 font-semibold">Stock Status</th>
            <th className="px-5 py-4 font-semibold">Product Status</th>
            <th className="px-5 py-4 text-right font-semibold">Actions</th>
          </tr>
        </thead>

        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {products.map((product) => {
            const stockStatus = getStockStatus(product);

            return (
              <tr
                key={product.id}
                className="transition hover:bg-emerald-50/40 dark:hover:bg-slate-800/50"
              >
                <td className="px-5 py-4">
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 shrink-0 items-center
                      justify-center rounded-lg bg-emerald-50
                      text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400">
                      <Package size={19} />
                    </div>
                    <div>
                      <p className="font-semibold text-slate-800 dark:text-white">
                        {product.name}
                      </p>
                      <p className="mt-1 text-xs text-slate-400">
                        ID: PRD-{String(product.id).padStart(4, "0")}
                      </p>
                    </div>
                  </div>
                </td>

                <td className="px-5 py-4 font-medium text-slate-600 dark:text-slate-300">
                  {product.sku}
                </td>

                <td className="px-5 py-4 text-slate-600 dark:text-slate-300">
                  {product.category}
                </td>

                <td className="px-5 py-4 text-slate-600 dark:text-slate-300">
                  {product.supplier}
                </td>

                <td className="whitespace-nowrap px-5 py-4 font-semibold text-slate-800 dark:text-white">
                  ${Number(product.sellingPrice).toFixed(2)}
                </td>

                <td className="px-5 py-4">
                  <span className="font-semibold text-slate-700 dark:text-slate-200">
                    {product.stock}
                  </span>
                  <span className="ml-1 text-xs text-slate-400">/ {product.minimumStock} min</span>
                </td>

                <td className="px-5 py-4">
                  <span className={`inline-flex whitespace-nowrap rounded-full
                    px-3 py-1 text-xs font-medium ${stockStatus.className}`}>
                    {stockStatus.label}
                  </span>
                </td>

                <td className="px-5 py-4">
                  <span className={`rounded-full px-3 py-1 text-xs font-semibold ${product.status === "Active" ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>
                    {product.status}
                  </span>
                </td>

                <td className="px-5 py-4">
                  <div className="flex justify-end gap-1">
                    <button
                      onClick={() => onView(product)}
                      title="View product"
                      className="rounded-lg p-2 text-slate-400 hover:bg-slate-100
                        hover:text-emerald-700 dark:hover:bg-slate-700"
                    >
                      <Eye size={17} />
                    </button>

                    <button
                      onClick={() => onEdit(product)}
                      title="Edit product"
                      className="rounded-lg p-2 text-slate-400 hover:bg-slate-100
                        hover:text-blue-600 dark:hover:bg-slate-700"
                    >
                      <Pencil size={17} />
                    </button>

                    {product.status === "Active" ? (
                      <button
                        onClick={() => onDelete(product)}
                        title="Deactivate product"
                        className="rounded-lg p-2 text-slate-400 hover:bg-amber-50
                          hover:text-amber-700 dark:hover:bg-amber-900/30"
                      >
                        <Power size={17} />
                      </button>
                    ) : (
                      <button
                        onClick={() => onReactivate(product)}
                        title="Reactivate product"
                        className="rounded-lg p-2 text-slate-400 hover:bg-emerald-50
                          hover:text-emerald-700 dark:hover:bg-emerald-900/30"
                      >
                        <RotateCcw size={17} />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default ProductTable;
