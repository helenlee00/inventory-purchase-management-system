
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "./context/AuthContext.jsx";
import ProtectedRoute from "./routes/ProtectedRoute.jsx";
import MainLayout from "./layouts/MainLayout.jsx";

// Pages
import Login from "./pages/Login.jsx";
import ChangePassword from "./pages/ChangePassword.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Products from "./pages/Products.jsx";
import ProductCategories from "./pages/ProductCategories.jsx";
import Warehouses from "./pages/Warehouses.jsx";
import Suppliers from "./pages/Suppliers.jsx";
import Inventory from "./pages/Inventory.jsx";
import GoodsReceipts from "./pages/GoodsReceipts.jsx";
import StockIssues from "./pages/StockIssues.jsx";
import StockCounts from "./pages/StockCounts.jsx";
import StockAdjustments from "./pages/StockAdjustments.jsx";
import Users from "./pages/Users.jsx";
import AuditLogs from "./pages/AuditLogs.jsx";
import Reports from "./pages/Reports.jsx";

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          {/* Login */}
          <Route path="/login" element={<Login />} />

          {/* Protected routes */}
          <Route element={<ProtectedRoute />}>
            <Route element={<MainLayout />}>

              {/* Change Password */}
              <Route
                path="/change-password"
                element={<ChangePassword />}
              />

              {/* Dashboard */}
              <Route
                path="/"
                element={<Dashboard />}
              />

              {/* Master Data Management */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="MASTER_DATA_MANAGE" />
                }
              >
                <Route
                  path="/products"
                  element={<Products />}
                />

                <Route
                  path="/products/categories"
                  element={<ProductCategories />}
                />

                <Route
                  path="/suppliers"
                  element={<Suppliers />}
                />

                <Route
                  path="/warehouses"
                  element={<Warehouses />}
                />
              </Route>

              {/* Inventory Management */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="INVENTORY_VIEW" />
                }
              >
                <Route
                  path="/inventory"
                  element={<Inventory />}
                />
              </Route>

              {/* Goods Receipt Management */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="GOODS_RECEIPT_MANAGE" />
                }
              >
                <Route
                  path="/goods-receipts"
                  element={<GoodsReceipts />}
                />
              </Route>

              {/* Stock Issue Management */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="STOCK_ISSUE_MANAGE" />
                }
              >
                <Route
                  path="/stock-issues"
                  element={<StockIssues />}
                />
              </Route>

              {/* Stock Count Management */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="STOCK_COUNT_MANAGE" />
                }
              >
                <Route
                  path="/stock-counts"
                  element={<StockCounts />}
                />
              </Route>

              {/* Stock Adjustment Management */}
              <Route element={<ProtectedRoute requiredPermission="STOCK_ADJUST" />}>
                <Route path="/stock-adjustments" element={<StockAdjustments />} />
              </Route>

              {/* Reports */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="REPORT_VIEW" />
                }
              >
                <Route
                  path="/reports"
                  element={<Reports />}
                />
              </Route>

              {/* User Management */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="USER_MANAGE" />
                }
              >
                <Route
                  path="/users"
                  element={<Users />}
                />
              </Route>

              {/* Audit Logs */}
              <Route
                element={
                  <ProtectedRoute requiredPermission="AUDIT_LOG_VIEW" />
                }
              >
                <Route
                  path="/audit-logs"
                  element={<AuditLogs />}
                />
              </Route>

            </Route>
          </Route>

          {/* Unknown routes */}
          <Route
            path="*"
            element={<Navigate to="/" replace />}
          />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
