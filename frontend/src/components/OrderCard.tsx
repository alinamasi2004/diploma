import { Link } from 'react-router-dom';
import { StatusBadge } from './StatusBadge';
import { formatPrice, formatDate } from '@/utils/labels';
import type { OrderListItem, Order } from '@/types';

export function OrderCard({ order, linkBase = '' }: { order: OrderListItem | Order; linkBase?: string }) {
  const approx = (order as OrderListItem).is_address_approximate;
  const dist = (order as OrderListItem).distance_km;
  const desc = (order as Order).description;

  return (
    <Link to={`${linkBase}/${order.id}`} className="card card-link">
      <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontWeight: 700, fontSize: 16, color: 'var(--text)' }}>
            № {order.id} · {order.title}
          </div>
          <div className="muted" style={{ marginTop: 4 }}>
            📂 {order.category?.name} · 📍 {order.address_public_area || 'район не указан'}
          </div>
          {desc && (
            <div className="muted" style={{ marginTop: 6, fontSize: 13,
              overflow: 'hidden', textOverflow: 'ellipsis', display: '-webkit-box',
              WebkitLineClamp: 2, WebkitBoxOrient: 'vertical' }}>
              {desc}
            </div>
          )}
          <div className="row wrap" style={{ marginTop: 10, gap: 8, fontSize: 12 }}>
            {typeof dist === 'number' && (
              <span className="badge" style={{ background: 'var(--primary-subtle)', color: 'var(--primary-dark)' }}>
                {dist} км от вас
              </span>
            )}
            {approx && (
              <span className="badge" style={{ background: '#fef3c7', color: '#92400e' }}>
                🔒 Адрес скрыт
              </span>
            )}
            <span className="muted">создан {formatDate(order.created_at)}</span>
          </div>
          <div style={{ marginTop: 10, fontWeight: 800, fontSize: 18, color: 'var(--primary-dark)' }}>
            {formatPrice(order.price)}
          </div>
        </div>
        <StatusBadge status={order.status} />
      </div>
    </Link>
  );
}
