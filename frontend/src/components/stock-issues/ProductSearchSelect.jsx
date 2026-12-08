import { useMemo, useState } from "react";
import { Check, ChevronDown, Search } from "lucide-react";

/** Searchable product picker for every product line in a stock issue. */
export default function ProductSearchSelect({ products, value, onChange, inputClass }) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);

  const activeProducts = useMemo(() => products.filter((product) => {
    const status = String(product.status ?? "").trim().toUpperCase();
    // The catalog API may expose either ACTIVE or Active. Exclude explicitly
    // inactive records, while keeping records without status metadata selectable.
    return !status || status === "ACTIVE";
  }), [products]);
  const selected = activeProducts.find((product) => String(product.id) === String(value));
  const filtered = useMemo(() => {
    const term = query.trim().toLocaleLowerCase();
    if (!term) return activeProducts;
    return activeProducts.filter((product) =>
      `${product.name} ${product.sku}`.toLocaleLowerCase().includes(term)
    );
  }, [activeProducts, query]);

  return (
    <div className="relative mt-1.5">
      <div className="relative">
        <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          role="combobox"
          aria-expanded={open}
          aria-autocomplete="list"
          value={open ? query : selected ? `${selected.name} (${selected.sku})` : ""}
          onFocus={() => {
            setQuery("");
            setOpen(true);
          }}
          onChange={(event) => {
            setQuery(event.target.value);
            setOpen(true);
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") setOpen(false);
          }}
          placeholder="Search product or SKU..."
          className={`${inputClass} pl-9 pr-9`}
        />
        <ChevronDown size={16} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-slate-400" />
      </div>

      {open && (
        <>
          <button
            type="button"
            aria-label="Close product search results"
            className="fixed inset-0 z-10 cursor-default"
            onClick={() => setOpen(false)}
          />
          <div role="listbox" className="absolute z-20 mt-1 max-h-60 w-full overflow-y-auto rounded-lg border border-slate-200 bg-white p-1 shadow-xl dark:border-slate-700 dark:bg-slate-900">
            {filtered.length ? filtered.map((product) => (
              <button
                key={product.id}
                type="button"
                role="option"
                aria-selected={String(product.id) === String(value)}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => {
                  onChange(String(product.id));
                  setOpen(false);
                  setQuery("");
                }}
                className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm text-slate-700 hover:bg-emerald-50 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                <span>{product.name} <span className="text-slate-400">({product.sku})</span></span>
                {String(product.id) === String(value) && <Check size={15} className="text-emerald-700" />}
              </button>
            )) : (
              <p className="px-3 py-3 text-sm text-slate-500 dark:text-slate-400">
                {products.length === 0
                  ? "Product list is empty. Check the catalog API or add a product."
                  : activeProducts.length === 0
                    ? "No active products are available."
                    : "No matching products."}
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
