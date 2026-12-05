
import { AlertTriangle, X } from "lucide-react";

function DeleteProductModal({ product, onClose, onConfirm }) {
  if (!product) return null;

  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center
      bg-slate-950/40 p-4 backdrop-blur-[2px]">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl
        dark:bg-slate-900">

        <div className="flex items-center justify-between">
          <div className="flex h-11 w-11 items-center justify-center
            rounded-full bg-red-50 text-red-600 dark:bg-red-900/30">
            <AlertTriangle size={22} />
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100
              dark:hover:bg-slate-800"
          >
            <X size={19} />
          </button>
        </div>

        <h2 className="mt-4 text-lg font-bold text-slate-800 dark:text-white">
          Deactivate Product?
        </h2>

        <p className="mt-2 text-sm leading-6 text-slate-500 dark:text-slate-400">
          Are you sure you want to deactivate{" "}
          <strong className="text-slate-800 dark:text-white">
            {product.name}
          </strong>
          ? The product and its history will be kept. You can reactivate it later.
        </p>

        <div className="mt-6 flex justify-end gap-3">
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-200 px-4 py-2.5
              text-sm font-medium text-slate-600
              dark:border-slate-700 dark:text-slate-300"
          >
            Cancel
          </button>

          <button
            onClick={onConfirm}
            className="rounded-lg bg-red-600 px-4 py-2.5 text-sm
              font-semibold text-white hover:bg-red-700"
          >
            Deactivate Product
          </button>
        </div>
      </div>
    </div>
  );
}

export default DeleteProductModal;
