import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ordersApi } from '@/api/endpoints';
import { OrderCard } from '@/components/OrderCard';
import { EmptyState } from '@/components/EmptyState';
import type { OrderStatus } from '@/types';

const FILTERS: { label: string; statuses?: OrderStatus[] }[] = [
  { label: 'Все' },
  { label: 'Активные', statuses: ['published', 'assigned', 'paid', 'in_progress', 'work_marked_done'] },
  { label: 'Проблемные', statuses: ['dispute_opened', 'emergency_flagged'] },
  { label: 'Завершённые', statuses: ['confirmed', 'resolved_paid', 'resolved_partial', 'resolved_refund'] },
  { label: 'Отменённые', statuses: ['cancelled', 'blocked'] },
];

export function CustomerOrdersPage() {
  const [filter, setFilter] = useState(0);
  const { data, isLoading } = useQuery({
    queryKey: ['orders'],
    queryFn: () => ordersApi.list().then((r) => r.data),
  });

  const allowedStatuses = FILTERS[filter].statuses;
  const visible = (data?.results || []).filter(
    (o) => !allowedStatuses || allowedStatuses.includes(o.status),
  );

  return (
    <div>
      <div className="header">
        <h1>Мои заказы</h1>
        <Link to="/customer/orders/new"><button>+ Новый заказ</button></Link>
      </div>

      <div className="chip-row">
        {FILTERS.map((f, i) => (
          <button
            key={f.label}
            className={`chip ${i === filter ? 'active' : ''}`}
            onClick={() => setFilter(i)}
          >
            {f.label}
          </button>
        ))}
      </div>

      {isLoading && <div className="muted">Загружаем…</div>}
      {data && visible.length === 0 && (
        data.results.length === 0 ? (
          <EmptyState icon="📋" title="Пока нет заказов"
            description="Создайте первый заказ — мастера увидят его в вашем районе."
            actionLabel="Создать заказ" actionTo="/customer/orders/new" />
        ) : (
          <EmptyState icon="🔍" title="По этому фильтру ничего нет"
            description="Попробуйте выбрать другой фильтр выше." />
        )
      )}
      {visible.map((o) => (
        <OrderCard key={o.id} order={o} linkBase="/customer/orders" />
      ))}
    </div>
  );
}
