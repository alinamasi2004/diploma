import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ordersApi, profileApi } from '@/api/endpoints';
import { OrderCard } from '@/components/OrderCard';
import { MapPicker, type MapMarker } from '@/components/MapPicker';
import { EmptyState } from '@/components/EmptyState';
import { StatusBadge } from '@/components/StatusBadge';
import { formatPrice, formatDate } from '@/utils/labels';
import type { OrderListItem } from '@/types';

export function AvailableOrdersPage() {
  const profile = useQuery({
    queryKey: ['master-me'],
    queryFn: () => profileApi.master().then((r) => r.data),
  });
  const { data, isLoading } = useQuery({
    queryKey: ['orders-available'],
    queryFn: () => ordersApi.available().then((r) => r.data),
    refetchInterval: 10000,
  });

  const orders: OrderListItem[] = data?.results || [];
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const selected = orders.find((o) => o.id === selectedId) || null;

  const markers: MapMarker[] = useMemo(
    () =>
      orders
        .filter((o) => typeof o.latitude === 'number' && typeof o.longitude === 'number')
        .map((o) => ({
          id: o.id,
          lat: o.latitude as number,
          lng: o.longitude as number,
          title: `№${o.id} · ${o.title}`,
          active: o.id === selectedId,
          onClick: () => setSelectedId(o.id),
        })),
    [orders, selectedId],
  );

  return (
    <div>
      <h1>Доступные заказы</h1>
      <p className="muted" style={{ marginBottom: 16 }}>
        Заказы в радиусе вашей работы и по вашим категориям. Точный адрес откроется после принятия заказа.
      </p>

      {profile.data && (
        <MapPicker
          lat={profile.data.latitude ?? undefined}
          lng={profile.data.longitude ?? undefined}
          radiusKm={profile.data.work_radius_km}
          showMarker={false}
          markers={markers}
          readonly
          height={420}
        />
      )}

      {/* Карточка выбранного маркера */}
      {selected && (
        <div className="card" style={{ marginTop: 16, borderColor: 'var(--primary-light)', borderWidth: 2 }}>
          <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div style={{ flex: 1 }}>
              <div style={{ fontWeight: 700, fontSize: 16 }}>
                № {selected.id} · {selected.title}
              </div>
              <div className="muted" style={{ marginTop: 4 }}>
                📂 {selected.category?.name} · 📍 {selected.address_public_area || 'район не указан'}
              </div>
              <div className="row wrap" style={{ marginTop: 8, gap: 8, fontSize: 12 }}>
                {typeof selected.distance_km === 'number' && (
                  <span className="badge" style={{ background: 'var(--primary-subtle)', color: 'var(--primary-dark)' }}>
                    {selected.distance_km} км от вас
                  </span>
                )}
                <span className="badge" style={{ background: '#fef3c7', color: '#92400e' }}>
                  🔒 Точный адрес скрыт до принятия
                </span>
                <span className="muted">создан {formatDate(selected.created_at)}</span>
              </div>
              <div style={{ marginTop: 10, fontWeight: 800, fontSize: 18, color: 'var(--primary-dark)' }}>
                {formatPrice(selected.price)}
              </div>
            </div>
            <div className="stack" style={{ alignItems: 'flex-end' }}>
              <StatusBadge status={selected.status} />
              <Link to={`/master/orders/${selected.id}`}>
                <button>Открыть заказ →</button>
              </Link>
              <button className="ghost" onClick={() => setSelectedId(null)}>Закрыть</button>
            </div>
          </div>
        </div>
      )}

      <h2 style={{ marginTop: 24 }}>Список заказов</h2>
      {isLoading && <div className="muted">Загружаем…</div>}
      {!isLoading && orders.length === 0 && (
        <EmptyState
          icon="🔍"
          title="Подходящих заказов нет"
          description="Попробуйте расширить радиус или добавить ещё категории в профиле."
          actionLabel="Настроить профиль"
          actionTo="/master/profile"
        />
      )}
      {orders.map((o) => (
        <OrderCard key={o.id} order={o} linkBase="/master/orders" />
      ))}
    </div>
  );
}
