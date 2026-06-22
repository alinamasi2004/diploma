import { useState } from 'react';
import { NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/store/auth';
import { ROLE_LABEL } from '@/utils/labels';
import type { UserRole } from '@/types';

const NAV: Record<UserRole, { to: string; label: string; icon: string }[]> = {
  customer: [
    { to: '/customer', label: 'Главная', icon: '🏠' },
    { to: '/customer/orders/new', label: 'Новый заказ', icon: '➕' },
    { to: '/customer/orders', label: 'Мои заказы', icon: '📋' },
    { to: '/notifications', label: 'Уведомления', icon: '🔔' },
  ],
  master: [
    { to: '/master', label: 'Главная', icon: '🏠' },
    { to: '/master/profile', label: 'Профиль', icon: '👤' },
    { to: '/master/available', label: 'Доступные', icon: '🔍' },
    { to: '/master/orders', label: 'Мои заказы', icon: '📋' },
    { to: '/master/disputes', label: 'Арбитраж', icon: '⚖️' },
    { to: '/notifications', label: 'Уведомления', icon: '🔔' },
  ],
  support: [
    { to: '/support', label: 'Главная', icon: '🏠' },
    { to: '/support/incidents', label: 'Экстренные', icon: '🚨' },
    { to: '/support/disputes', label: 'Споры', icon: '⚖️' },
    { to: '/support/action-log', label: 'Журнал', icon: '📜' },
    { to: '/support/users', label: 'Пользователи', icon: '👥' },
    { to: '/notifications', label: 'Уведомления', icon: '🔔' },
  ],
};

export function Layout() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  if (!user) return <Outlet />;

  const menu = NAV[user.role];
  const current = menu.find((m) => loc.pathname === m.to || loc.pathname.startsWith(m.to + '/')) || menu[0];

  return (
    <div className="layout">
      {/* Десктопный сайдбар */}
      <aside className="sidebar sidebar-desktop">
        <SidebarContent
          menu={menu} role={user.role} phone={user.phone}
          onLogout={async () => { await logout(); nav('/login'); }}
        />
      </aside>

      {/* Мобильная верхняя панель */}
      <div className="mobile-topbar">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <button className="ghost" onClick={() => setMobileOpen(true)} aria-label="меню"
                  style={{ fontSize: 20, padding: '4px 10px', color: '#fff' }}>☰</button>
          <div>
            <div style={{ fontWeight: 700, fontSize: 14 }}>HomeService</div>
            <div style={{ fontSize: 11, opacity: 0.8 }}>{current.label}</div>
          </div>
        </div>
        <div style={{ fontSize: 11, opacity: 0.85 }}>{ROLE_LABEL[user.role]}</div>
      </div>

      {/* Мобильный drawer */}
      {mobileOpen && (
        <>
          <div className="mobile-drawer-backdrop" onClick={() => setMobileOpen(false)} />
          <aside className="sidebar mobile-drawer" onClick={(e) => e.stopPropagation()}>
            <SidebarContent
              menu={menu} role={user.role} phone={user.phone}
              onNavigate={() => setMobileOpen(false)}
              onLogout={async () => { await logout(); nav('/login'); }}
            />
          </aside>
        </>
      )}

      <main className="layout-main">
        <Outlet />
      </main>
    </div>
  );
}

function SidebarContent({
  menu, role, phone, onLogout, onNavigate,
}: {
  menu: { to: string; label: string; icon: string }[];
  role: UserRole; phone: string;
  onLogout: () => void; onNavigate?: () => void;
}) {
  return (
    <>
      <div className="brand">HomeService</div>
      <div className="brand-tag">Бытовые услуги</div>

      <div className="user-chip">
        <strong>{ROLE_LABEL[role]}</strong>
        {phone}
      </div>

      <nav style={{ flex: 1 }}>
        {menu.map((m) => (
          <NavLink
            key={m.to} to={m.to}
            className={({ isActive }) => (isActive ? 'active' : '')}
            end={m.to.split('/').length <= 2}
            onClick={onNavigate}
          >
            <span style={{ fontSize: 16 }}>{m.icon}</span>
            <span>{m.label}</span>
          </NavLink>
        ))}
      </nav>

      <button onClick={onLogout}>Выйти</button>
    </>
  );
}
