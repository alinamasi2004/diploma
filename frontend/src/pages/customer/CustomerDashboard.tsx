import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ordersApi } from '@/api/endpoints';
import { OrderCard } from '@/components/OrderCard';

export function CustomerDashboard() {
  const { data, isLoading } = useQuery({
    queryKey: ['orders'],
    queryFn: () => ordersApi.list().then((r) => r.data),
  });

  const active = (data?.results || []).filter((o) =>
    ['published', 'assigned', 'paid', 'in_progress', 'work_marked_done'].includes(o.status),
  );
  const needsAttention = (data?.results || []).filter((o) =>
    ['dispute_opened', 'emergency_flagged'].includes(o.status),
  );

  return (
    <div>
      <div className="header">
        <div>
          <h1>Добро пожаловать</h1>
          <div className="muted">Управляйте своими заказами и следите за их статусом.</div>
        </div>
        <Link to="/customer/orders/new"><button>+ Новый заказ</button></Link>
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', marginBottom: 24 }}>
        <Link to="/customer/orders" className="stat-tile">
          <div className="stat-label">Всего заказов</div>
          <div className="stat-value">{data?.count ?? '—'}</div>
        </Link>
        <Link to="/customer/orders" className="stat-tile">
          <div className="stat-label">Активные</div>
          <div className="stat-value">{active.length}</div>
        </Link>
        <Link to="/customer/orders" className={`stat-tile ${needsAttention.length ? 'alert' : ''}`}>
          <div className="stat-label">Требуют внимания</div>
          <div className="stat-value">{needsAttention.length}</div>
        </Link>
      </div>

      {needsAttention.length > 0 && (
        <>
          <h2>Требуют внимания</h2>
          {needsAttention.map((o) => <OrderCard key={o.id} order={o} linkBase="/customer/orders" />)}
        </>
      )}

      <h2>Активные заказы</h2>
      {isLoading && <div className="muted">Загружаем…</div>}
      {active.length === 0 && !isLoading && (
        <div className="card muted" style={{ textAlign: 'center', padding: 32 }}>
          У вас нет активных заказов. Нажмите «Новый заказ», чтобы создать первый.
        </div>
      )}
      {active.map((o) => <OrderCard key={o.id} order={o} linkBase="/customer/orders" />)}
    </div>
  );
}
