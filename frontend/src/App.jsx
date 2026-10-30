import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./AuthContext";
import { AgentClaimPage, AgentHome, ClaimChatPage, CustomerHome, LoginPage, NewClaimPage, RegisterPage } from "./pages";

function Guard({ role, children }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (role && user.role !== role) return <Navigate to={user.role === "agent" ? "/agent" : "/"} replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/" element={<Guard role="customer"><CustomerHome /></Guard>} />
      <Route path="/claims/new" element={<Guard role="customer"><NewClaimPage /></Guard>} />
      <Route path="/claims/:id" element={<Guard role="customer"><ClaimChatPage /></Guard>} />
      <Route path="/agent" element={<Guard role="agent"><AgentHome /></Guard>} />
      <Route path="/agent/claims/:id" element={<Guard role="agent"><AgentClaimPage /></Guard>} />
    </Routes>
  );
}
