import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext.jsx";
import ProtectedRoute from "./routes/ProtectedRoute.jsx";
import MainLayout from "./layouts/MainLayout.jsx";
import Login from "./pages/Login.jsx";
import ChangePassword from "./pages/ChangePassword.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Products from "./pages/Products.jsx";
import Inventory from "./pages/Inventory.jsx";
import GoodsReceipts from "./pages/GoodsReceipts.jsx";
import Users from "./pages/Users.jsx";

function Placeholder({ title }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-8 dark:border-slate-800 dark:bg-slate-900">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-white">{title}</h1>
      <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">This module is under development.</p>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<MainLayout />}>
              <Route path="/change-password" element={<ChangePassword />} />
              <Route path="/" element={<Dashboard />} />

              <Route element={<ProtectedRoute requiredPermission="MASTER_DATA_MANAGE" />}>
                <Route path="/products" element={<Products />} />
                <Route path="/products/categories" element={<Placeholder title="Product Categories" />} />
                <Route path="/suppliers" element={<Placeholder title="Suppliers" />} />
              </Route>

              <Route element={<ProtectedRoute requiredPermission="INVENTORY_VIEW" />}>
                <Route path="/inventory" element={<Inventory />} />
              </Route>

              <Route element={<ProtectedRoute requiredPermission="GOODS_RECEIPT_MANAGE" />}>
                <Route path="/goods-receipts" element={<GoodsReceipts />} />
              </Route>

              <Route element={<ProtectedRoute requiredPermission="REPORT_VIEW" />}>
                <Route path="/reports" element={<Placeholder title="Reports" />} />
              </Route>

              <Route element={<ProtectedRoute requiredPermission="USER_MANAGE" />}>
                <Route path="/users" element={<Users />} />
              </Route>
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
