import { Routes, Route, Navigate } from 'react-router-dom';
import { Layout } from '@/components/Layout';
import { ProtectedRoute, RoleGuard } from '@/components/Guards';
import { HomePage } from '@/pages/public/HomePage';
import { LoginPage } from '@/pages/public/LoginPage';
import { RegisterPage } from '@/pages/public/RegisterPage';
import { CustomerDashboard } from '@/pages/customer/CustomerDashboard';
import { CustomerOrdersPage } from '@/pages/customer/CustomerOrdersPage';
import { CreateOrderPage } from '@/pages/customer/CreateOrderPage';
import { OrderDetailPage } from '@/pages/shared/OrderDetailPage';
import { MasterDashboard } from '@/pages/master/MasterDashboard';
import { MasterOrdersPage } from '@/pages/master/MasterOrdersPage';
import { MasterProfilePage } from '@/pages/master/MasterProfilePage';
import { AvailableOrdersPage } from '@/pages/master/AvailableOrdersPage';
import { JudgeDisputesPage } from '@/pages/master/JudgeDisputesPage';
import { SupportDashboard } from '@/pages/support/SupportDashboard';
import { EmergencyIncidentsPage, SupportIncidentDetailPage } from '@/pages/support/IncidentPages';
import { SupportDisputesPage, SupportActionLogPage, UsersModerationPage, SupportDisputeDetailPage } from '@/pages/support/AdminPages';
import { NotificationsPage, ReviewPage } from '@/pages/shared/SharedPages';
import { useAuth } from '@/store/auth';

function RootRedirect() {
  const user = useAuth((s) => s.user);
  if (!user) return <HomePage />;
  return <Navigate to={`/${user.role}`} replace />;
}

export function AppRoutes() {
  return (
    <Routes>
      {/* Public */}
      <Route path="/" element={<RootRedirect />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      {/* Authenticated area with sidebar */}
      <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
        {/* Customer */}
        <Route path="/customer" element={<RoleGuard role="customer"><CustomerDashboard /></RoleGuard>} />
        <Route path="/customer/orders" element={<RoleGuard role="customer"><CustomerOrdersPage /></RoleGuard>} />
        <Route path="/customer/orders/new" element={<RoleGuard role="customer"><CreateOrderPage /></RoleGuard>} />
        <Route path="/customer/orders/:id" element={<RoleGuard role="customer"><OrderDetailPage /></RoleGuard>} />

        {/* Master */}
        <Route path="/master" element={<RoleGuard role="master"><MasterDashboard /></RoleGuard>} />
        <Route path="/master/profile" element={<RoleGuard role="master"><MasterProfilePage /></RoleGuard>} />
        <Route path="/master/available" element={<RoleGuard role="master"><AvailableOrdersPage /></RoleGuard>} />
        <Route path="/master/orders" element={<RoleGuard role="master"><MasterOrdersPage /></RoleGuard>} />
        <Route path="/master/orders/:id" element={<RoleGuard role="master"><OrderDetailPage /></RoleGuard>} />
        <Route path="/master/disputes" element={<RoleGuard role="master"><JudgeDisputesPage /></RoleGuard>} />

        {/* Support */}
        <Route path="/support" element={<RoleGuard role="support"><SupportDashboard /></RoleGuard>} />
        <Route path="/support/incidents" element={<RoleGuard role="support"><EmergencyIncidentsPage /></RoleGuard>} />
        <Route path="/support/incidents/:id" element={<RoleGuard role="support"><SupportIncidentDetailPage /></RoleGuard>} />
        <Route path="/support/disputes" element={<RoleGuard role="support"><SupportDisputesPage /></RoleGuard>} />
        <Route path="/support/disputes/:id" element={<RoleGuard role="support"><SupportDisputeDetailPage /></RoleGuard>} />
        <Route path="/support/action-log" element={<RoleGuard role="support"><SupportActionLogPage /></RoleGuard>} />
        <Route path="/support/users" element={<RoleGuard role="support"><UsersModerationPage /></RoleGuard>} />

        {/* Shared (any authenticated role) */}
        <Route path="/orders/:id" element={<OrderDetailPage />} />
        <Route path="/orders/:orderId/review" element={<ReviewPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
