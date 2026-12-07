
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Plus,
  Search,
  Download,
  Package,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  ChevronLeft,
  ChevronRight,
  SlidersHorizontal,
} from "lucide-react";

import ProductTable from "../components/products/ProductTable";
import ProductModal from "../components/products/ProductModal";
import DeleteProductModal from "../components/products/DeleteProductModal";

import { getApiErrorMessage } from "../services/api";
import { listCategories, listInventoryBalances, listProducts, createProduct as createProductApi, updateProduct as updateProductApi, setProductStatus } from "../services/catalogApi";
import useUrlSearch from "../hooks/useUrlSearch";

function Products() {
  // Product information
  const [products, setProducts] = useState([]);
  const [categoryRecords, setCategoryRecords] = useState([]);

  // Inventory information
  const [inventory, setInventory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");

  // Search and filters
  const [search, setSearch] = useUrlSearch();
  const [categoryFilter, setCategoryFilter] =
    useState("All Categories");
  const [statusFilter, setStatusFilter] =
    useState("All Status");

  // Pagination
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(8);

  // Modal states
  const [modalMode, setModalMode] = useState(null);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [deleteProduct, setDeleteProduct] = useState(null);

  const fetchCatalog = useCallback(() => Promise.all([listProducts(), listCategories(), listInventoryBalances()]), []);

  useEffect(() => {
    let active = true;
    fetchCatalog()
      .then(([productRows, categoryRows, inventoryRows]) => {
        if (!active) return;
        setProducts(productRows);
        setCategoryRecords(categoryRows);
        setInventory(inventoryRows);
      })
      .catch((requestError) => { if (active) setPageError(getApiErrorMessage(requestError, "Unable to load product data.")); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [fetchCatalog]);

  const refreshCatalog = async () => {
    const [productRows, categoryRows, inventoryRows] = await fetchCatalog();
    setProducts(productRows);
    setCategoryRecords(categoryRows);
    setInventory(inventoryRows);
    setPageError("");
  };

  // Calculate stock from Inventory records
  const productsWithStock = useMemo(() => {
    return products.map((product) => {
      const totalStock = inventory
        .filter((item) => item.productId === product.id)
        .reduce(
          (total, item) => total + Number(item.quantity),
          0
        );

      return {
        ...product,
        stock: totalStock,
        minimumStock: Number(product.minimumStock ?? 10),
      };
    });
  }, [products, inventory]);

  // Search and filter products
  const filteredProducts = useMemo(() => {
    return productsWithStock.filter((product) => {
      const keyword = search.trim().toLowerCase();

      const matchesSearch =
        product.name.toLowerCase().includes(keyword) ||
        product.sku.toLowerCase().includes(keyword);

      const matchesCategory =
        categoryFilter === "All Categories" ||
        product.category === categoryFilter;

      const matchesStatus =
        statusFilter === "All Status" ||
        (statusFilter === "Active" &&
          product.status === "Active") ||
        (statusFilter === "Inactive" &&
          product.status === "Inactive") ||
        (statusFilter === "In Stock" &&
          product.stock > 0 && product.stock >= product.minimumStock) ||
        (statusFilter === "Low Stock" &&
          product.stock > 0 &&
          product.stock < product.minimumStock) ||
        (statusFilter === "Out of Stock" &&
          product.stock === 0);

      return (
        matchesSearch &&
        matchesCategory &&
        matchesStatus
      );
    });
  }, [
    productsWithStock,
    search,
    categoryFilter,
    statusFilter,
  ]);

  // Pagination
  const totalPages = Math.max(
    1,
    Math.ceil(filteredProducts.length / pageSize)
  );

  const displayedProducts = filteredProducts.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  // Dashboard statistics
  const activeCount = productsWithStock.filter(
    (product) => product.status === "Active"
  ).length;

  const lowStockCount = productsWithStock.filter(
    (product) =>
      product.stock > 0 && product.stock < product.minimumStock
  ).length;

  const outOfStockCount = productsWithStock.filter(
    (product) => product.stock === 0
  ).length;

  // Open modal
  const openModal = (mode, product = null) => {
    setModalMode(mode);
    setSelectedProduct(product);
  };

  // Close modal
  const closeModal = () => {
    setModalMode(null);
    setSelectedProduct(null);
  };

  // Save product
  const saveProduct = async (form) => {
    const category = categoryRecords.find((record) => record.name === form.category && (record.status === "ACTIVE" || record.name === selectedProduct?.category));
    if (!category) {
      return { error: "Choose an active product category." };
    }
    try {
      if (modalMode === "add") {
        await createProductApi(form, category.id);
        setCurrentPage(1);
      } else if (modalMode === "edit") {
        await updateProductApi(selectedProduct.id, form, category.id);
      }
      await refreshCatalog();
      return { success: true };
    } catch (requestError) {
      return { error: getApiErrorMessage(requestError, "Unable to save product.") };
    }
  };

  // Deactivate product instead of permanently deleting it
  const confirmDelete = async () => {
    if (!deleteProduct) return;
    try {
      await setProductStatus(deleteProduct.id, false);
      await refreshCatalog();
      setDeleteProduct(null);
    } catch (requestError) {
      setPageError(getApiErrorMessage(requestError, "Unable to deactivate product."));
    }
  };

  const reactivateProduct = async (product) => {
    try {
      await setProductStatus(product.id, true);
      await refreshCatalog();
    } catch (requestError) {
      setPageError(getApiErrorMessage(requestError, "Unable to reactivate product."));
    }
  };

  // Export products to CSV
  const exportCSV = () => {
    const headers = [
      "ID",
      "SKU",
      "Product Name",
      "Category",
      "Base Unit",
      "Stock",
      "Minimum Stock",
      "Status",
    ];

    const rows = filteredProducts.map((product) => [
      product.id,
      product.sku,
      product.name,
      product.category,
      product.baseUnit,
      product.stock,
      product.minimumStock,
      product.status,
    ]);

    const csv = [headers, ...rows]
      .map((row) =>
        row
          .map(
            (value) =>
              `"${String(value ?? "").replace(/"/g, '""')}"`
          )
          .join(",")
      )
      .join("\n");

    const blob = new Blob(["\uFEFF" + csv], {
      type: "text/csv;charset=utf-8;",
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "products.csv";
    link.click();

    URL.revokeObjectURL(url);
  };

  // Common select style
  const selectClass =
    "rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-600 outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200";

  // Summary cards
  const stats = [
    {
      title: "Total Products",
      value: products.length,
      icon: Package,
      color:
        "text-emerald-700 bg-emerald-50 dark:bg-emerald-900/30 dark:text-emerald-400",
    },
    {
      title: "Active Products",
      value: activeCount,
      icon: CheckCircle2,
      color:
        "text-blue-700 bg-blue-50 dark:bg-blue-900/30 dark:text-blue-400",
    },
    {
      title: "Low Stock",
      value: lowStockCount,
      icon: AlertTriangle,
      color:
        "text-amber-700 bg-amber-50 dark:bg-amber-900/30 dark:text-amber-400",
    },
    {
      title: "Out of Stock",
      value: outOfStockCount,
      icon: XCircle,
      color:
        "text-red-700 bg-red-50 dark:bg-red-900/30 dark:text-red-400",
    },
  ];

  return (
    <div className="mx-auto max-w-[1600px] space-y-6">

      {/* Page heading */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>Product Management</span>
            <span>/</span>
            <span className="text-emerald-700 dark:text-emerald-400">
              All Products
            </span>
          </div>

          <h1 className="mt-2 text-2xl font-bold text-slate-800 dark:text-white">
            Product List
          </h1>

          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Manage your products and product information.
          </p>
        </div>

        <button
          onClick={() => openModal("add")}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-800"
        >
          <Plus size={18} />
          Create Product
        </button>
      </div>

      {pageError && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300">{pageError}</div>}

      {/* Summary cards */}
      <div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
        {stats.map((item) => {
          const Icon = item.icon;

          return (
            <div
              key={item.title}
              className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm text-slate-500 dark:text-slate-400">
                  {item.title}
                </p>

                <div className={`rounded-lg p-2 ${item.color}`}>
                  <Icon size={19} />
                </div>
              </div>

              <p className="mt-3 text-2xl font-bold text-slate-800 dark:text-white">
                {item.value}
              </p>
            </div>
          );
        })}
      </div>

      {/* Product table panel */}
      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">

        {/* Search and filters */}
        <div className="border-b border-slate-100 p-5 dark:border-slate-800">
          <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">

            {/* Search */}
            <div className="relative w-full xl:max-w-sm">
              <Search
                size={18}
                className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
              />

              <input
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setCurrentPage(1);
                }}
                placeholder="Search product name or SKU..."
                className="w-full rounded-lg border border-slate-200 bg-white py-2.5 pl-10 pr-4 text-sm outline-none focus:border-emerald-600 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>

            {/* Filters */}
            <div className="flex flex-wrap items-center gap-2">

              <select
                value={categoryFilter}
                onChange={(e) => {
                  setCategoryFilter(e.target.value);
                  setCurrentPage(1);
                }}
                className={selectClass}
              >
                <option>All Categories</option>
                {categoryRecords.map((category) => (
                  <option key={category.id} value={category.name}>{category.name}</option>
                ))}
              </select>

              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setCurrentPage(1);
                }}
                className={selectClass}
              >
                <option>All Status</option>
                <option>Active</option>
                <option>Inactive</option>
                <option>In Stock</option>
                <option>Low Stock</option>
                <option>Out of Stock</option>
              </select>

              <button
                onClick={exportCSV}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Download size={17} />
                <span className="hidden sm:inline">
                  Export CSV
                </span>
              </button>
            </div>
          </div>

          <div className="mt-4 flex items-center gap-2 text-xs text-slate-400">
            <SlidersHorizontal size={14} />
            <span>
              Showing {filteredProducts.length} matching products
            </span>
          </div>
        </div>

        {/* Product table */}
        {loading ? <div className="px-5 py-12 text-center text-sm text-slate-400">Loading products…</div> : <ProductTable
          products={displayedProducts}
          onView={(product) => openModal("view", product)}
          onEdit={(product) => openModal("edit", product)}
          onDelete={setDeleteProduct}
          onReactivate={reactivateProduct}
        />}

        {/* Pagination */}
        <div className="flex flex-col items-center justify-between gap-3 border-t border-slate-100 px-5 py-4 sm:flex-row dark:border-slate-800">

          <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
            <span>Rows per page:</span>

            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setCurrentPage(1);
              }}
              className="rounded-md border border-slate-200 bg-white px-2 py-1 outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            >
              <option value={5}>5</option>
              <option value={8}>8</option>
              <option value={10}>10</option>
            </select>
          </div>

          <div className="flex items-center gap-2">
            <span className="mr-2 text-xs text-slate-400">
              Page {currentPage} of {totalPages}
            </span>

            <button
              disabled={currentPage === 1}
              onClick={() => setCurrentPage((page) => page - 1)}
              className="rounded-lg border border-slate-200 p-2 text-slate-500 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:hover:bg-slate-800 dark:text-slate-400"
            >
              <ChevronLeft size={17} />
            </button>

            <button
              disabled={currentPage === totalPages}
              onClick={() => setCurrentPage((page) => page + 1)}
              className="rounded-lg border border-slate-200 p-2 text-slate-500 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 dark:border-slate-700 dark:hover:bg-slate-800 dark:text-slate-400"
            >
              <ChevronRight size={17} />
            </button>
          </div>
        </div>
      </section>

      {/* Product modal */}
      {modalMode && (
        <ProductModal
          mode={modalMode}
          product={selectedProduct}
          categories={categoryRecords.filter((category) => category.status === "ACTIVE" || category.name === selectedProduct?.category)}
          onClose={closeModal}
          onSave={saveProduct}
        />
      )}

      {/* Delete confirmation modal */}
      <DeleteProductModal
        product={deleteProduct}
        onClose={() => setDeleteProduct(null)}
        onConfirm={confirmDelete}
      />
    </div>
  );
}

export default Products;
