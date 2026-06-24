import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext.jsx";
import Login from "./pages/Login.jsx";
import Home from "./pages/Home.jsx";
import ClientList from "./pages/ClientList.jsx";
import ClientDetail from "./pages/ClientDetail.jsx";
import UserManagement from "./pages/UserManagement.jsx";

function RequireAuth({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ padding: "3rem", fontFamily: "system-ui", color: "#888" }}>Loading…</div>;
  return user ? children : <Navigate to="/login" replace />;
}

function RequireAdmin({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ padding: "3rem", fontFamily: "system-ui", color: "#888" }}>Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return user.role === "admin" ? children : <Navigate to="/" replace />;
}

function AppRoutes() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/" element={<RequireAuth><Home /></RequireAuth>} />
      <Route path="/clients" element={<RequireAuth><ClientList /></RequireAuth>} />
      <Route path="/clients/:clientId" element={<RequireAuth><ClientDetail /></RequireAuth>} />
      <Route path="/users" element={<RequireAdmin><UserManagement /></RequireAdmin>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
