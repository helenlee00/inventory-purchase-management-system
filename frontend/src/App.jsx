
import { BrowserRouter, Routes, Route } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import Dashboard from "./pages/Dashboard";
import Products from "./pages/Products";

function Placeholder({ title }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-8
      dark:border-slate-800 dark:bg-slate-900">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-white">
        {title}
      </h1>
      <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
        This module is under development.
      </p>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<MainLayout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/products" element={<Products />} />
          <Route path="/products/categories" element={<Placeholder title="Product Categories" />} />
          <Route path="/inventory" element={<Placeholder title="Inventory Management" />} />
          <Route path="/purchase-orders" element={<Placeholder title="Purchase Orders" />} />
          <Route path="/suppliers" element={<Placeholder title="Suppliers" />} />
          <Route path="/reports" element={<Placeholder title="Reports" />} />
          <Route path="/users" element={<Placeholder title="Users" />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
