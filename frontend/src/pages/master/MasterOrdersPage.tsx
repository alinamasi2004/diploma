import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ordersApi } from '@/api/endpoints';
import { OrderCard } from '@/components/OrderCard';
import { EmptyState } from '@/components/EmptyState';
import type { OrderStatus } from '@/types';

const FILTERS: { label: string; statuses?: OrderStatus[] }[] = [
  { label: 'Все' },
  { label: 'Активные', statuses: ['assigned', 'paid', 'in_progress', 'work_marked_done'] },
  { label: 'Проблемные', statuses: ['dispute_opened', 'emergency_flagged'] },
  { label: 'Завершённые', statuses: ['confirmed', 'resolved_paid', 'resolved_partial', 'resolved_refund'] },
];

export function MasterOrdersPage() {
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
        <Link to="/master/available"><button>Найти заказы</button></Link>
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
          <EmptyState icon="📋" title="Пока нет принятых заказов"
            description="Загляните в раздел «Доступные» — там могут быть заказы в вашем районе."
            actionLabel="Доступные заказы" actionTo="/master/available" />
        ) : (
          <EmptyState icon="🔍" title="По этому фильтру ничего нет" />
        )
      )}
      {visible.map((o) => (
        <OrderCard key={o.id} order={o} linkBase="/master/orders" />
      ))}
    </div>
  );
}
