import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/store/auth';
import type { UserRole } from '@/types';

/**
 * Гард для авторизованных маршрутов.
 * Пока идёт bootstrap (initializing=true) — показываем заглушку,
 * а не редиректим на /login. Это устраняет ситуацию, когда после
 * перезагрузки страницы пользователя на мгновение выкидывает.
 */
export function ProtectedRoute({ children }: { children: ReactNode }) {
  const user = useAuth((s) => s.user);
  const initializing = useAuth((s) => s.initializing);
  const loc = useLocation();

  if (initializing) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '60vh' }}>
        <div className="muted">Загружаем…</div>
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: loc.pathname }} replace />;
  }
  return <>{children}</>;
}

export function RoleGuard({ role, children }: { role: UserRole; children: ReactNode }) {
  const user = useAuth((s) => s.user);
  if (!user) return null;
  if (user.role !== role && user.role !== 'support') {
    return <Navigate to={`/${user.role}`} replace />;
  }
  return <>{children}</>;
}
