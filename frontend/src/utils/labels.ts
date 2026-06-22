import type {
  OrderStatus, PaymentStatus, PayoutStatus, DisputeStatus,
  DisputeResolution, EmergencyStatus, EmergencyPriority,
  SupportActionType, UserRole,
} from '@/types';

export const ORDER_STATUS_LABEL: Record<OrderStatus, string> = {
  created: 'Создан',
  payment_pending: 'Ожидает оплаты',
  published: 'Опубликован',
  assigned: 'Мастер назначен',
  paid: 'Оплачен',
  in_progress: 'В работе',
  work_marked_done: 'Выполнен мастером',
  confirmed: 'Подтверждён',
  dispute_opened: 'Открыт спор',
  emergency_flagged: 'Экстренная ситуация',
  resolved_paid: 'Выплата мастеру',
  resolved_partial: 'Частичный возврат',
  resolved_refund: 'Полный возврат',
  cancelled: 'Отменён',
  blocked: 'Заблокирован',
};

export const ORDER_STATUS_COLOR: Record<OrderStatus, { bg: string; fg: string }> = {
  created:           { bg: '#f1f5f9', fg: '#475569' },
  payment_pending:   { bg: '#fef3c7', fg: '#92400e' },
  published:         { bg: '#dbeafe', fg: '#1e40af' },
  assigned:          { bg: '#e0e7ff', fg: '#3730a3' },
  paid:              { bg: '#cffafe', fg: '#0e7490' },
  in_progress:       { bg: '#ede9fe', fg: '#5b21b6' },
  work_marked_done:  { bg: '#d1fae5', fg: '#065f46' },
  confirmed:         { bg: '#10b981', fg: '#ffffff' },
  dispute_opened:    { bg: '#fee2e2', fg: '#991b1b' },
  emergency_flagged: { bg: '#dc2626', fg: '#ffffff' },
  resolved_paid:     { bg: '#10b981', fg: '#ffffff' },
  resolved_partial:  { bg: '#fed7aa', fg: '#9a3412' },
  resolved_refund:   { bg: '#bae6fd', fg: '#075985' },
  cancelled:         { bg: '#f1f5f9', fg: '#64748b' },
  blocked:           { bg: '#1f2937', fg: '#ffffff' },
};

export const PAYMENT_STATUS_LABEL: Record<PaymentStatus, string> = {
  pending: 'Ожидает оплаты',
  held: 'Заморожено на эскроу',
  captured: 'Списано в пользу мастера',
  refunded: 'Возвращено заказчику',
  partially_refunded: 'Частично возвращено',
  failed: 'Ошибка платежа',
  cancelled: 'Платёж отменён',
};

export const PAYOUT_STATUS_LABEL: Record<PayoutStatus, string> = {
  pending: 'Ожидает',
  scheduled: 'Запланирована',
  paid: 'Выплачена',
  failed: 'Ошибка выплаты',
  cancelled: 'Отменена',
};

export const DISPUTE_STATUS_LABEL: Record<DisputeStatus, string> = {
  opened: 'Открыт',
  voting: 'Голосование',
  resolved: 'Разрешён',
  cancelled: 'Отменён',
};

export const DISPUTE_RESOLUTION_LABEL: Record<DisputeResolution, string> = {
  pay_master: 'Выплата мастеру',
  partial_refund: 'Частичный возврат',
  full_refund: 'Полный возврат',
};

export const EMERGENCY_STATUS_LABEL: Record<EmergencyStatus, string> = {
  open: 'Открыто',
  in_review: 'В работе у поддержки',
  resolved: 'Решено',
  rejected: 'Отклонено',
};

export const EMERGENCY_PRIORITY_LABEL: Record<EmergencyPriority, string> = {
  normal: 'Обычный',
  high: 'Высокий',
  critical: 'Критический',
};

export const EMERGENCY_PRIORITY_COLOR: Record<EmergencyPriority, string> = {
  normal: '#94a3b8',
  high: '#f59e0b',
  critical: '#dc2626',
};

export const SUPPORT_ACTION_LABEL: Record<SupportActionType, string> = {
  full_refund: 'Полный возврат заказчику',
  partial_refund: 'Частичный возврат (50/50)',
  pay_master: 'Выплата мастеру',
  block_master: 'Блокировка мастера',
  block_customer: 'Блокировка заказчика',
  unblock_user: 'Разблокировка пользователя',
  close_incident: 'Закрытие обращения без действий',
  force_close_order: 'Принудительное закрытие заказа',
};

export const ROLE_LABEL: Record<UserRole, string> = {
  customer: 'Заказчик',
  master: 'Мастер',
  support: 'Поддержка',
};

// Этапы жизненного цикла заказа — разные для разных ролей
export const ORDER_TIMELINE_CUSTOMER: { status: OrderStatus; label: string }[] = [
  { status: 'published',        label: 'Заказ опубликован' },
  { status: 'assigned',         label: 'Мастер согласился' },
  { status: 'paid',             label: 'Оплачен' },
  { status: 'in_progress',      label: 'Работа началась' },
  { status: 'work_marked_done', label: 'Мастер отметил выполнение' },
  { status: 'confirmed',        label: 'Подтверждено' },
];

export const ORDER_TIMELINE_MASTER: { status: OrderStatus; label: string }[] = [
  { status: 'assigned',         label: 'Заказ принят' },
  { status: 'paid',             label: 'Можно начинать работу' },
  { status: 'in_progress',      label: 'В работе' },
  { status: 'work_marked_done', label: 'Отмечен как выполненный' },
  { status: 'confirmed',        label: 'Подтверждён заказчиком' },
];

export const ORDER_TIMELINE_SUPPORT: { status: OrderStatus; label: string }[] = [
  { status: 'created',          label: 'Создан' },
  { status: 'published',        label: 'Опубликован' },
  { status: 'assigned',         label: 'Мастер назначен' },
  { status: 'paid',             label: 'Оплачен' },
  { status: 'in_progress',      label: 'В работе' },
  { status: 'work_marked_done', label: 'Выполнен мастером' },
  { status: 'confirmed',        label: 'Подтверждён' },
];

// Старый export для обратной совместимости с компонентом OrderTimeline
export const ORDER_TIMELINE = ORDER_TIMELINE_CUSTOMER;

export function formatPrice(value: string | number): string {
  const n = typeof value === 'string' ? Number(value) : value;
  if (Number.isNaN(n)) return '—';
  return `${n.toLocaleString('ru-RU')} ₽`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString('ru-RU');
  } catch {
    return '—';
  }
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleDateString('ru-RU');
  } catch {
    return '—';
  }
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
  } catch {
    return '—';
  }
}

/** Извлекает читаемое сообщение из axios-ошибки. */
export function apiErrorMessage(err: unknown, fallback = 'Не удалось выполнить действие.'): string {
  const e = err as { response?: { data?: { error?: { message?: string }; detail?: string } }; message?: string };
  return (
    e?.response?.data?.error?.message
    || e?.response?.data?.detail
    || e?.message
    || fallback
  );
}
