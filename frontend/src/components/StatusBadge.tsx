import type { OrderStatus } from '@/types';
import { ORDER_STATUS_LABEL, ORDER_STATUS_COLOR } from '@/utils/labels';

export function StatusBadge({ status }: { status: OrderStatus }) {
  const c = ORDER_STATUS_COLOR[status];
  return (
    <span className="badge" style={{ background: c.bg, color: c.fg }}>
      {ORDER_STATUS_LABEL[status]}
    </span>
  );
}
