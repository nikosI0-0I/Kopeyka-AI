import { Navigate, Route, Routes } from "react-router-dom";
import { PrivateRoute } from "./auth";
import Layout from "./Layout";
import AuthPage from "./pages/AuthPage";
import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import Calendar from "./pages/Calendar";
import Budgets from "./pages/Budgets";
import Assistant from "./pages/Assistant";
import Admin from "./pages/Admin";
import "./App.css";
export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage />} />
      <Route path="/register" element={<AuthPage register />} />
      <Route element={<PrivateRoute />}>
        <Route element={<Layout />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/transactions" element={<Transactions />} />
          <Route path="/calendar" element={<Calendar />} />
          <Route path="/budgets" element={<Budgets />} />
          <Route path="/assistant" element={<Assistant />} />
          <Route element={<PrivateRoute admin />}>
            <Route path="/admin" element={<Admin />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
