import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ordersApi, profileApi } from '@/api/endpoints';
import { OrderCard } from '@/components/OrderCard';

export function MasterDashboard() {
  const profile = useQuery({
    queryKey: ['master-me'],
    queryFn: () => profileApi.master().then((r) => r.data),
  });
  const orders = useQuery({
    queryKey: ['orders'],
    queryFn: () => ordersApi.list().then((r) => r.data),
  });
  const available = useQuery({
    queryKey: ['orders-available'],
    queryFn: () => ordersApi.available().then((r) => r.data),
    enabled: profile.data?.is_configured === true,
  });

  const active = (orders.data?.results || []).filter((o) =>
    ['assigned', 'paid', 'in_progress', 'work_marked_done'].includes(o.status),
  );
  const issues = (orders.data?.results || []).filter((o) =>
    ['dispute_opened', 'emergency_flagged'].includes(o.status),
  );

  return (
    <div>
      <div className="header">
        <div>
          <h1>Кабинет мастера</h1>
          <div className="muted">Ваши заказы, статус профиля и доступные задачи в районе.</div>
        </div>
      </div>

      {profile.data && !profile.data.is_configured && (
        <div className="banner banner-warning">
          ⚠ Ваш профиль не настроен. Укажите категории, базовое местоположение и радиус, чтобы получать заказы.{' '}
          <Link to="/master/profile" style={{ fontWeight: 600 }}>Настроить профиль →</Link>
        </div>
      )}

      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', marginBottom: 24 }}>
        <Link to="/master/available" className="stat-tile">
          <div className="stat-label">Доступно в радиусе</div>
          <div className="stat-value">{available.data?.count ?? '—'}</div>
        </Link>
        <Link to="/master/orders" className="stat-tile">
          <div className="stat-label">Активных</div>
          <div className="stat-value">{active.length}</div>
        </Link>
        <Link to="/master/orders" className={`stat-tile ${issues.length ? 'alert' : ''}`}>
          <div className="stat-label">Проблемных</div>
          <div className="stat-value">{issues.length}</div>
        </Link>
        <Link to="/master/profile" className="stat-tile">
          <div className="stat-label">Завершено всего</div>
          <div className="stat-value">{profile.data?.completed_orders_count ?? '—'}</div>
        </Link>
      </div>

      {issues.length > 0 && (
        <>
          <h2>Требуют внимания</h2>
          {issues.map((o) => <OrderCard key={o.id} order={o} linkBase="/master/orders" />)}
        </>
      )}

      <h2>Активные заказы</h2>
      {orders.isLoading && <div className="muted">Загружаем…</div>}
      {active.length === 0 && !orders.isLoading && (
        <div className="card muted" style={{ textAlign: 'center', padding: 32 }}>
          У вас нет активных заказов. Загляните в раздел <Link to="/master/available">Доступные</Link>.
        </div>
      )}
      {active.map((o) => <OrderCard key={o.id} order={o} linkBase="/master/orders" />)}
    </div>
  );
}
