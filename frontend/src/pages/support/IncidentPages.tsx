import { useState } from 'react';
import { Link, useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { supportApi, ordersApi } from '@/api/endpoints';
import type { SupportActionType, EmergencyPriority, EmergencyStatus } from '@/types';
import { EmptyState } from '@/components/EmptyState';

const PRIO_LABEL: Record<EmergencyPriority, string> = {
  normal: 'Обычный',
  high: 'Высокий',
  critical: 'Критический',
};
const PRIO_COLOR: Record<EmergencyPriority, string> = {
  normal: '#94a3b8',
  high: '#f59e0b',
  critical: '#dc2626',
};
const STATUS_LABEL: Record<EmergencyStatus, string> = {
  open: 'Открыт',
  in_review: 'В работе',
  resolved: 'Решён',
  rejected: 'Отклонён',
};
const ACTION_LABEL: Record<SupportActionType, string> = {
  pay_master: 'Выплатить мастеру (закрыть в его пользу)',
  partial_refund: 'Частичный возврат (50/50)',
  full_refund: 'Полный возврат заказчику',
  block_master: 'Заблокировать мастера',
  block_customer: 'Заблокировать заказчика',
  unblock_user: 'Разблокировать пользователя',
  close_incident: 'Закрыть обращение (без денежных действий)',
  force_close_order: 'Принудительно закрыть заказ',
};

export function EmergencyIncidentsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['incidents'],
    queryFn: () => supportApi.incidents().then((r) => r.data),
    refetchInterval: 10000,
  });

  if (isLoading) return <div className="muted">Загружаем…</div>;

  return (
    <div>
      <h1>Экстренные обращения</h1>
      <p className="muted" style={{ marginBottom: 20 }}>
        Список открытых и текущих экстренных обращений от пользователей. Возьмите в работу и примите решение.
      </p>
      {data?.results.length === 0 && (
        <EmptyState icon="✅" title="Экстренных обращений нет"
          description="Все обращения обработаны. Это хороший знак." />
      )}
      {data?.results.map((inc) => (
        <Link key={inc.id} to={`/support/incidents/${inc.id}`} className="card card-link">
          <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
            <div style={{ flex: 1 }}>
              <strong style={{ fontSize: 16 }}>
                Обращение № {inc.id} · заказ № {inc.order_id}
              </strong>
              <div className="muted" style={{ marginTop: 4 }}>
                Статус: {STATUS_LABEL[inc.status]} · создано {new Date(inc.created_at).toLocaleString('ru-RU')}
              </div>
              <div style={{ marginTop: 10 }}>{inc.reason.slice(0, 240)}</div>
            </div>
            <span className="badge" style={{ background: PRIO_COLOR[inc.priority], color: '#fff' }}>
              {PRIO_LABEL[inc.priority]}
            </span>
          </div>
        </Link>
      ))}
    </div>
  );
}

export function SupportIncidentDetailPage() {
  const { id } = useParams();
  const incidentId = Number(id);
  const qc = useQueryClient();
  const nav = useNavigate();

  const inc = useQuery({
    queryKey: ['incident', incidentId],
    queryFn: () => supportApi.incident(incidentId).then((r) => r.data),
  });
  const order = useQuery({
    queryKey: ['order', inc.data?.order_id],
    queryFn: () => ordersApi.get(inc.data!.order_id).then((r) => r.data),
    enabled: !!inc.data,
  });

  const take = useMutation({
    mutationFn: () => supportApi.takeIncident(incidentId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['incident', incidentId] }),
  });

  const [action, setAction] = useState<SupportActionType>('pay_master');
  const [comment, setComment] = useState('');

  const resolve = useMutation({
    mutationFn: () => supportApi.resolveIncident(incidentId, action, comment),
    onSuccess: () => nav('/support/incidents'),
  });

  if (inc.isLoading || !inc.data) return <div className="muted">Загружаем…</div>;
  const i = inc.data;

  return (
    <div>
      <Link to="/support/incidents" className="auth-back">← К списку обращений</Link>
      <h1>Обращение № {i.id}</h1>
      <div className="card stack">
        <div><strong>Заказ:</strong> <Link to={`/orders/${i.order_id}`}>№ {i.order_id}</Link></div>
        <div><strong>Статус:</strong> {STATUS_LABEL[i.status]}</div>
        <div>
          <strong>Приоритет:</strong>{' '}
          <span className="badge" style={{ background: PRIO_COLOR[i.priority], color: '#fff' }}>
            {PRIO_LABEL[i.priority]}
          </span>
        </div>
        <div><strong>Причина:</strong> {i.reason}</div>
        <div className="muted">Создано: {new Date(i.created_at).toLocaleString('ru-RU')}</div>
      </div>

      {order.data && (
        <div className="card stack">
          <strong>Контекст заказа</strong>
          <div>{order.data.title} — {Number(order.data.price).toLocaleString('ru-RU')} ₽</div>
          <div className="muted">{order.data.description}</div>
          <div><strong>Адрес:</strong> {order.data.address_full}</div>
          <div className="muted">Заказчик № {order.data.customer_id} · Мастер № {order.data.master_id ?? '—'}</div>
        </div>
      )}

      {i.status === 'open' && (
        <button onClick={() => take.mutate()} disabled={take.isPending}>
          {take.isPending ? '…' : 'Взять в работу'}
        </button>
      )}

      {i.status === 'in_review' && (
        <div className="card stack">
          <h3 style={{ margin: 0 }}>Решение</h3>
          <label>
            Действие
            <select value={action} onChange={(e) => setAction(e.target.value as SupportActionType)}>
              {(Object.keys(ACTION_LABEL) as SupportActionType[]).map((a) => (
                <option key={a} value={a}>{ACTION_LABEL[a]}</option>
              ))}
            </select>
          </label>
          <label>
            Комментарий (попадёт в журнал действий)
            <textarea
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              rows={3}
              placeholder="Кратко опишите обоснование решения"
            />
          </label>
          <button onClick={() => resolve.mutate()} disabled={resolve.isPending}>
            {resolve.isPending ? 'Применяем…' : 'Применить решение'}
          </button>
          {resolve.isError && <div className="error">Не удалось применить решение.</div>}
        </div>
      )}

      {(i.status === 'resolved' || i.status === 'rejected') && (
        <div className="banner banner-success">
          Обращение закрыто {i.handled_at ? new Date(i.handled_at).toLocaleString('ru-RU') : ''}.
        </div>
      )}
    </div>
  );
}
