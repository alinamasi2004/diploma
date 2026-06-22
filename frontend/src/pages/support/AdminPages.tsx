import { useQuery, useMutation } from '@tanstack/react-query';
import { disputesApi, supportApi } from '@/api/endpoints';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { SupportActionType, DisputeStatus, DisputeResolution } from '@/types';
import { EmptyState } from '@/components/EmptyState';

const STATUS_LABEL: Record<DisputeStatus, string> = {
  opened: 'Открыт',
  voting: 'Голосование',
  resolved: 'Решён',
  cancelled: 'Отменён',
};
const RESOLUTION_LABEL: Record<DisputeResolution, string> = {
  pay_master: 'выплатить мастеру',
  partial_refund: 'частичный возврат',
  full_refund: 'полный возврат',
};
const ACTION_LABEL: Record<SupportActionType, string> = {
  full_refund: 'Полный возврат',
  partial_refund: 'Частичный возврат',
  pay_master: 'Выплата мастеру',
  block_master: 'Блокировка мастера',
  block_customer: 'Блокировка заказчика',
  unblock_user: 'Разблокировка',
  close_incident: 'Закрытие обращения',
  force_close_order: 'Принудительное закрытие',
};

export function SupportDisputesPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['disputes'],
    queryFn: () => disputesApi.list().then((r) => r.data),
  });
  if (isLoading) return <div className="muted">Загружаем…</div>;
  return (
    <div>
      <h1>Споры</h1>
      <p className="muted" style={{ marginBottom: 20 }}>
        Список активных и завершённых споров с указанием количества проголосовавших судей.
      </p>
      {data?.results.length === 0 && (
        <EmptyState icon="⚖️" title="Активных споров нет" />
      )}
      {data?.results.map((d) => (
        <Link key={d.id} to={`/support/disputes/${d.id}`} className="card card-link">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <strong>Спор № {d.id} · заказ № {d.order_id}</strong>
            <span className="badge" style={{ background: 'var(--primary-subtle)', color: 'var(--primary-dark)' }}>
              {STATUS_LABEL[d.status]}{d.resolution ? ` → ${RESOLUTION_LABEL[d.resolution]}` : ''}
            </span>
          </div>
          <div style={{ marginTop: 8 }}>{d.reason}</div>
          <div className="muted" style={{ marginTop: 10 }}>
            Проголосовало судей: {d.judges.filter((j) => j.vote).length} из {d.judges.length}
          </div>
        </Link>
      ))}
    </div>
  );
}

export function SupportActionLogPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['action-log'],
    queryFn: () => supportApi.actionLog().then((r) => r.data),
  });
  if (isLoading) return <div className="muted">Загружаем…</div>;
  return (
    <div>
      <h1>Журнал действий</h1>
      <p className="muted" style={{ marginBottom: 20 }}>
        Каждое привилегированное действие поддержки фиксируется автоматически.
      </p>
      <table className="data-table">
        <thead>
          <tr>
            <th>Когда</th>
            <th>Действие</th>
            <th>Заказ</th>
            <th>Оператор</th>
            <th>Изменение статуса</th>
            <th>Комментарий</th>
          </tr>
        </thead>
        <tbody>
          {data?.map((row) => (
            <tr key={row.id}>
              <td>{new Date(row.created_at).toLocaleString('ru-RU')}</td>
              <td><strong>{ACTION_LABEL[row.action_type] || row.action_type}</strong></td>
              <td>{row.order_id ?? '—'}</td>
              <td>№ {row.support_operator_id}</td>
              <td>
                <span className="muted">{row.previous_status || '—'}</span>
                {' → '}
                <strong>{row.new_status || '—'}</strong>
              </td>
              <td>{row.comment || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {data?.length === 0 && (
        <EmptyState icon="📜" title="Журнал пуст"
          description="Здесь появятся записи обо всех действиях поддержки." />
      )}
    </div>
  );
}

export function UsersModerationPage() {
  const [userId, setUserId] = useState('');
  const [comment, setComment] = useState('');
  const block = useMutation({
    mutationFn: () => supportApi.blockUser(Number(userId), comment),
  });

  return (
    <div>
      <h1>Модерация пользователей</h1>
      <p className="muted" style={{ marginBottom: 20 }}>
        Заблокировать пользователя по ID. Действие будет записано в журнал.
      </p>
      <form
        className="card stack"
        onSubmit={(e) => {
          e.preventDefault();
          block.mutate();
        }}
      >
        <label>
          ID пользователя
          <input value={userId} onChange={(e) => setUserId(e.target.value)} required />
        </label>
        <label>
          Причина
          <textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={2} required />
        </label>
        <button className="danger" type="submit" disabled={block.isPending}>
          {block.isPending ? 'Блокируем…' : 'Заблокировать'}
        </button>
        {block.isSuccess && (
          <div className="banner banner-success">
            Пользователь заблокирован. Запись в журнале № {block.data?.data.id}.
          </div>
        )}
        {block.isError && <div className="error">Не удалось заблокировать.</div>}
      </form>
    </div>
  );
}


// =====================================================================
// SupportDisputeDetailPage — ручное разрешение зависшего спора поддержкой.
// POST /api/support/disputes/<id>/resolve/
// =====================================================================
import { useParams, useNavigate } from 'react-router-dom';
import { ordersApi } from '@/api/endpoints';
import { ConfirmModal } from '@/components/ConfirmModal';
import { StatusBadge } from '@/components/StatusBadge';
import { DISPUTE_STATUS_LABEL, DISPUTE_RESOLUTION_LABEL, apiErrorMessage, formatPrice } from '@/utils/labels';

type Resolution = 'pay_master' | 'partial_refund' | 'full_refund';

const RES_LABELS: Record<Resolution, { label: string; style: '' | 'secondary' | 'danger'; emoji: string }> = {
  pay_master:     { label: 'Выплатить мастеру',     style: '',          emoji: '💰' },
  partial_refund: { label: 'Частичный возврат',     style: 'secondary', emoji: '⚖️' },
  full_refund:    { label: 'Полный возврат заказчику', style: 'danger',  emoji: '↩️' },
};

export function SupportDisputeDetailPage() {
  const { id } = useParams();
  const disputeId = Number(id);
  const nav = useNavigate();

  const dispQ = useQuery({
    queryKey: ['dispute', disputeId],
    queryFn: () => disputesApi.list().then((r) => r.data.results.find((d) => d.id === disputeId)),
  });

  const order = useQuery({
    queryKey: ['order', dispQ.data?.order_id],
    queryFn: () => ordersApi.get(dispQ.data!.order_id).then((r) => r.data),
    enabled: !!dispQ.data,
  });

  const [pending, setPending] = useState<Resolution | null>(null);
  const [comment, setComment] = useState('');

  const resolve = useMutation({
    mutationFn: () => supportApi.resolveDispute(disputeId, pending!, comment),
    onSuccess: () => nav('/support/disputes'),
  });

  if (dispQ.isLoading) return <div className="muted">Загружаем…</div>;
  if (!dispQ.data) return <div className="muted">Спор не найден.</div>;
  const d = dispQ.data;

  const votedCount = d.judges.filter((j) => j.vote).length;
  const isResolved = d.status === 'resolved';

  return (
    <div>
      <Link to="/support/disputes" style={{ display: 'inline-block', marginBottom: 12, fontSize: 13 }}>← К списку споров</Link>
      <div className="header">
        <div>
          <h1 style={{ margin: 0 }}>Спор № {d.id}</h1>
          <div className="muted">по заказу №{d.order_id}</div>
        </div>
        <span className="badge" style={{ background: 'var(--primary-subtle)', color: 'var(--primary-dark)' }}>
          {DISPUTE_STATUS_LABEL[d.status]}
        </span>
      </div>

      <div className="card stack">
        <div><strong>Причина:</strong> {d.reason}</div>
        {d.comment && <div className="muted">{d.comment}</div>}
        <div className="muted">
          Проголосовало судей: <strong>{votedCount}</strong> из {d.judges.length}
        </div>
        {d.resolution && (
          <div className="banner banner-info" style={{ margin: 0 }}>
            Решение голосования: <strong>{DISPUTE_RESOLUTION_LABEL[d.resolution]}</strong>
          </div>
        )}
      </div>

      {order.data && (
        <div className="card stack">
          <h3 style={{ margin: 0 }}>Контекст заказа</h3>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <div>
              <strong>{order.data.title}</strong>
              <div className="muted" style={{ marginTop: 4 }}>{order.data.category.name} · {order.data.address_public_area}</div>
            </div>
            <StatusBadge status={order.data.status} />
          </div>
          <div style={{ fontWeight: 800, color: 'var(--primary-dark)', fontSize: 18 }}>
            {formatPrice(order.data.price)}
          </div>
          <div className="muted">
            Заказчик № {order.data.customer_id} · Мастер № {order.data.master_id ?? '—'}
          </div>
          <Link to={`/orders/${order.data.id}`}>Открыть заказ →</Link>
        </div>
      )}

      {!isResolved && (
        <div className="card stack">
          <h3 style={{ margin: 0 }}>Ручное разрешение</h3>
          <div className="muted">
            Используйте, если спор завис (мастера-судьи не голосуют) или требуется административное вмешательство.
            Действие будет записано в журнал.
          </div>
          <div className="row wrap" style={{ gap: 10 }}>
            {(Object.keys(RES_LABELS) as Resolution[]).map((r) => (
              <button
                key={r}
                className={RES_LABELS[r].style}
                onClick={() => { setPending(r); }}
              >
                {RES_LABELS[r].emoji} {RES_LABELS[r].label}
              </button>
            ))}
          </div>
        </div>
      )}

      {isResolved && (
        <div className="banner banner-success">Спор уже разрешён.</div>
      )}

      <ConfirmModal
        open={pending !== null}
        title={pending ? `${RES_LABELS[pending].label}?` : ''}
        confirmLabel={pending ? RES_LABELS[pending].label : ''}
        destructive={pending === 'full_refund'}
        loading={resolve.isPending}
        onConfirm={() => resolve.mutate()}
        onCancel={() => { setPending(null); setComment(''); }}
        body={
          <div className="stack">
            <div className="muted" style={{ fontSize: 14 }}>
              Действие будет записано в журнал поддержки с указанием комментария.
            </div>
            <label>
              Комментарий
              <textarea
                rows={3} value={comment}
                onChange={(e) => setComment(e.target.value)}
                placeholder="Обоснование принятого решения"
              />
            </label>
            {resolve.isError && (
              <div className="error">{apiErrorMessage(resolve.error, 'Не удалось разрешить спор.')}</div>
            )}
          </div>
        }
      />
    </div>
  );
}
