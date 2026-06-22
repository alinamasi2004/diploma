import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { ordersApi, reviewsApi } from '@/api/endpoints';
import { useAuth } from '@/store/auth';
import { StatusBadge } from '@/components/StatusBadge';
import { ChatPanel } from '@/components/ChatPanel';
import { EmergencyButton } from '@/components/EmergencyButton';
import { ConfirmModal } from '@/components/ConfirmModal';
import { ReviewForm } from '@/components/ReviewForm';
import { MapPicker } from '@/components/MapPicker';
import { OrderTimeline } from '@/components/OrderTimeline';
import { formatPrice, formatDateTime, apiErrorMessage } from '@/utils/labels';
import type { OrderStatus } from '@/types';

const COMPLETED_STATUSES: OrderStatus[] = ['confirmed', 'resolved_paid', 'resolved_partial', 'resolved_refund'];
const ACTIVE_FOR_DISPUTE: OrderStatus[] = ['paid', 'in_progress', 'work_marked_done'];
const PRE_PAID_STATUSES: OrderStatus[] = ['created', 'payment_pending', 'published', 'assigned'];

export function OrderDetailPage() {
  const { id } = useParams();
  const orderId = Number(id);
  const user = useAuth((s) => s.user)!;
  const qc = useQueryClient();
  const nav = useNavigate();

  const { data: order, isLoading } = useQuery({
    queryKey: ['order', orderId],
    queryFn: () => ordersApi.get(orderId).then((r) => r.data),
    refetchInterval: 5000,
  });

  const reviewsQ = useQuery({
    queryKey: ['reviews', orderId],
    queryFn: () => reviewsApi.forOrder(orderId).then((r) => r.data),
    enabled: !!order && COMPLETED_STATUSES.includes(order.status),
  });

  if (isLoading || !order) return <div className="muted">Загружаем…</div>;

  const invalidate = () => qc.invalidateQueries({ queryKey: ['order', orderId] });

  const isOwner = user.id === order.customer_id;
  const isAssignedMaster = order.master_id !== null && user.id === order.master_id;
  const canBrowseAsMaster = order.status === 'published' && !order.master_id && user.role === 'master';
  const isLocked = order.status === 'dispute_opened' || order.status === 'emergency_flagged';
  const isCompleted = COMPLETED_STATUSES.includes(order.status);
  const canSeeFull = order.can_see_full_address ?? (isOwner || isAssignedMaster || user.role === 'support');
  const isApprox = order.is_address_approximate ?? !canSeeFull;

  const myReview = reviewsQ.data?.find((r) => r.author_id === user.id);
  const canLeaveReview = isCompleted && (isOwner || isAssignedMaster) && !myReview;

  const statusHint = getStatusHint(order.status, isOwner, isAssignedMaster, canBrowseAsMaster);

  return (
    <div>
      <div className="header">
        <div>
          <h1 style={{ margin: 0 }}>Заказ № {order.id}</h1>
          <div className="muted">{order.category.name} · создан {formatDateTime(order.created_at)}</div>
        </div>
        <StatusBadge status={order.status} />
      </div>

      <OrderTimeline current={order.status} role={user.role} />

      {statusHint && (
        <div className={`banner banner-${statusHint.tone}`}>
          <strong>{statusHint.title}</strong>
          {statusHint.body && <div style={{ marginTop: 4, fontSize: 14 }}>{statusHint.body}</div>}
        </div>
      )}

      <SafeDealBanner order={order} />

      <div className="card stack">
        <div style={{ fontSize: 18, fontWeight: 700 }}>{order.title}</div>
        <div>{order.description}</div>
        <div style={{ fontSize: 22, fontWeight: 800, color: 'var(--primary-dark)' }}>
          {formatPrice(order.price)}
        </div>
      </div>

      <div className="card stack">
        <h3 style={{ margin: 0 }}>Адрес и безопасность</h3>
        <div className="muted">📍 Район: {order.address_public_area || 'не указан'}</div>
        {canSeeFull && order.address_full ? (
          <div className="banner banner-info" style={{ margin: 0 }}>
            <strong>Полный адрес:</strong> {order.address_full}
          </div>
        ) : (
          <div className="banner banner-warning" style={{ margin: 0 }}>
            🔒 Показан примерный район. Точный адрес откроется мастеру после принятия заказа.
          </div>
        )}
        {typeof order.latitude === 'number' && typeof order.longitude === 'number' && (
          <MapPicker
            lat={order.latitude}
            lng={order.longitude}
            approximate={isApprox}
            readonly
            height={300}
          />
        )}
      </div>

      {order.status === 'work_marked_done' && order.can_confirm_after && (
        <CooldownBanner until={order.can_confirm_after} canConfirmNow={order.can_confirm_now} isLocked={isLocked} />
      )}

      <ActionsSection
        order={order}
        isOwner={isOwner}
        isAssignedMaster={isAssignedMaster}
        canBrowseAsMaster={canBrowseAsMaster}
        isLocked={isLocked}
        onInvalidate={invalidate}
        onCancelled={() => nav(`/${user.role}/orders`)}
      />

      {order.master_id && (isOwner || isAssignedMaster || user.role === 'support') && (
        <ChatPanel orderId={orderId} />
      )}

      {isCompleted && (
        <div style={{ marginTop: 16 }}>
          <h2>Отзывы</h2>
          {canLeaveReview && <ReviewForm orderId={orderId} />}
          {reviewsQ.data?.map((r) => (
            <div key={r.id} className="card">
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <strong>Участник № {r.author_id} → участнику № {r.target_id}</strong>
                <span className="stars">{'★'.repeat(r.rating)}{'☆'.repeat(5 - r.rating)}</span>
              </div>
              {r.comment && <div style={{ marginTop: 8 }}>{r.comment}</div>}
              {!r.is_published && (
                <div className="muted" style={{ marginTop: 8, fontSize: 12 }}>
                  Скрыт, пока обе стороны не оставят отзыв.
                </div>
              )}
            </div>
          ))}
          {reviewsQ.data?.length === 0 && !canLeaveReview && (
            <div className="muted">Отзывов пока нет.</div>
          )}
        </div>
      )}
    </div>
  );
}

function getStatusHint(
  status: OrderStatus,
  isOwner: boolean,
  isAssignedMaster: boolean,
  canBrowseAsMaster: boolean,
): { title: string; body?: string; tone: 'info' | 'success' | 'warning' | 'danger' } | null {
  if (status === 'published' && isOwner) {
    return { title: 'Ожидаем отклика мастера', body: 'Заказ опубликован — мастера в вашем районе уже видят его. Вы можете оплатить его заранее.', tone: 'info' };
  }
  if (status === 'published' && canBrowseAsMaster) {
    return { title: 'Заказ доступен для принятия', tone: 'info' };
  }
  if (status === 'assigned' && isOwner) {
    return { title: 'Мастер согласился', body: 'Оплатите заказ, чтобы мастер мог начать работу.', tone: 'warning' };
  }
  if (status === 'assigned' && isAssignedMaster) {
    return { title: 'Ожидаем оплату заказчиком', tone: 'info' };
  }
  if (status === 'paid' && isOwner) {
    return { title: 'Средства заморожены на эскроу', body: 'Мастер может приступить к работе.', tone: 'success' };
  }
  if (status === 'paid' && isAssignedMaster) {
    return { title: 'Заказ оплачен — можно начинать', tone: 'success' };
  }
  if (status === 'in_progress' && isOwner) {
    return { title: 'Работа выполняется', tone: 'info' };
  }
  if (status === 'work_marked_done' && isAssignedMaster) {
    return { title: 'Ожидаем подтверждение заказчика', tone: 'info' };
  }
  if (status === 'dispute_opened') {
    return { title: 'Открыт спор', tone: 'warning' };
  }
  if (status === 'emergency_flagged') {
    return { title: 'Открыто экстренное обращение', tone: 'danger' };
  }
  return null;
}

function SafeDealBanner({ order }: { order: { status: OrderStatus } }) {
  const stage =
    ['created', 'published', 'assigned'].includes(order.status)
      ? { icon: '⏳', label: 'Ожидает оплаты', body: 'После оплаты средства будут заморожены на эскроу.' }
    : ['paid', 'in_progress', 'work_marked_done'].includes(order.status)
      ? { icon: '🛡️', label: 'Средства заморожены', body: 'Деньги хранятся на эскроу и перейдут мастеру после подтверждения.' }
    : ['confirmed', 'resolved_paid'].includes(order.status)
      ? { icon: '✅', label: 'Выплачено мастеру', body: 'Сделка завершена.' }
    : ['resolved_refund', 'resolved_partial', 'cancelled'].includes(order.status)
      ? { icon: '↩️', label: 'Возвращено заказчику' }
    : null;

  if (!stage) return null;
  return (
    <div className="banner banner-info" style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
      <span style={{ fontSize: 24 }}>{stage.icon}</span>
      <div>
        <strong>{stage.label}</strong>
        {stage.body && <div style={{ fontSize: 13, marginTop: 2 }}>{stage.body}</div>}
      </div>
    </div>
  );
}

interface ActionsProps {
  order: any;
  isOwner: boolean;
  isAssignedMaster: boolean;
  canBrowseAsMaster: boolean;
  isLocked: boolean;
  onInvalidate: () => void;
  onCancelled: () => void;
}

function ActionsSection({
  order, isOwner, isAssignedMaster, canBrowseAsMaster, isLocked,
  onInvalidate, onCancelled,
}: ActionsProps) {
  const priceFmt = formatPrice(order.price);
  const orderId = order.id;

  // ---- Главное действие ----
  let primary: React.ReactNode = null;

  // Заказчик может оплатить заказ на любом раннем статусе
  if (isOwner && PRE_PAID_STATUSES.includes(order.status)) {
    primary = (
      <ActionWithConfirm
        mutationFn={() => ordersApi.pay(orderId)}
        onDone={onInvalidate}
        label="Оплатить заказ"
        confirmTitle="Оплатить заказ"
        confirmBody={`Средства ${priceFmt} будут заморожены на эскроу. В тестовом режиме оплата всегда успешна.`}
      />
    );
  } else if (canBrowseAsMaster) {
    primary = (
      <ActionWithConfirm
        mutationFn={() => ordersApi.take(orderId)}
        onDone={onInvalidate}
        label="Принять заказ"
        confirmTitle="Принять этот заказ?"
        confirmBody="Вам откроется полный адрес, и вы станете назначенным мастером."
      />
    );
  } else if (isAssignedMaster && order.status === 'paid') {
    primary = (
      <ActionWithConfirm
        mutationFn={() => ordersApi.start(orderId)}
        onDone={onInvalidate}
        label="Начать работу"
        confirmTitle="Начать работу?"
      />
    );
  } else if (isAssignedMaster && order.status === 'in_progress') {
    primary = (
      <ActionWithConfirm
        mutationFn={() => ordersApi.markDone(orderId)}
        onDone={onInvalidate}
        label="Отметить как выполненный"
        confirmTitle="Отметить работу выполненной?"
        confirmBody="У заказчика появится период ожидания перед подтверждением."
      />
    );
  } else if (isOwner && order.status === 'work_marked_done') {
    primary = (
      <ActionWithConfirm
        mutationFn={() => ordersApi.confirm(orderId)}
        onDone={onInvalidate}
        label="Подтвердить выполнение"
        disabled={!order.can_confirm_now || isLocked}
        confirmTitle="Подтвердить и выплатить?"
        confirmBody={`Замороженные ${priceFmt} будут переведены мастеру.`}
      />
    );
  }

  const showSecondary = (isOwner || isAssignedMaster) && ACTIVE_FOR_DISPUTE.includes(order.status);
  const showCancel = isOwner && ['created', 'published', 'assigned', 'paid'].includes(order.status);

  if (!primary && !showSecondary && !showCancel) return null;

  return (
    <div className="card stack">
      <h3 style={{ margin: 0 }}>Действия</h3>
      {primary && (
        <div>
          <div className="muted" style={{ fontSize: 12, marginBottom: 6 }}>Основное</div>
          <div className="row wrap" style={{ gap: 10 }}>{primary}</div>
        </div>
      )}
      {showSecondary && (
        <div>
          <div className="muted" style={{ fontSize: 12, marginBottom: 6 }}>Спорные ситуации</div>
          <div className="row wrap" style={{ gap: 10 }}>
            <OpenDisputeFlow orderId={orderId} onDone={onInvalidate} />
            <EmergencyButton orderId={orderId} onDone={onInvalidate} />
          </div>
        </div>
      )}
      {showCancel && (
        <div>
          <div className="muted" style={{ fontSize: 12, marginBottom: 6 }}>Опасные действия</div>
          <div className="row wrap" style={{ gap: 10 }}>
            <ActionWithConfirm
              mutationFn={() => ordersApi.cancel(orderId)}
              onDone={onCancelled}
              label="Отменить заказ"
              destructive
              confirmTitle="Отменить этот заказ?"
              confirmBody="Если средства уже заморожены — они будут возвращены."
            />
          </div>
        </div>
      )}
    </div>
  );
}

function CooldownBanner({ until, canConfirmNow, isLocked }: { until: string; canConfirmNow: boolean; isLocked: boolean }) {
  const ms = new Date(until).getTime() - Date.now();
  const min = Math.max(0, Math.floor(ms / 60000));
  if (isLocked) return <div className="banner banner-danger">Заказ заблокирован. Подтверждение недоступно.</div>;
  if (canConfirmNow) return <div className="banner banner-success">Период ожидания истёк — можно подтвердить выполнение.</div>;
  return <div className="banner banner-warning">Подтверждение будет доступно примерно через {min} мин.</div>;
}

interface ActionProps {
  mutationFn: () => Promise<unknown>;
  onDone: () => void;
  label: string;
  disabled?: boolean;
  destructive?: boolean;
  confirmTitle: string;
  confirmBody?: string;
}

function ActionWithConfirm(props: ActionProps) {
  const [open, setOpen] = useState(false);
  const m = useMutation({
    mutationFn: props.mutationFn,
    onSuccess: () => { setOpen(false); props.onDone(); },
  });
  return (
    <>
      <button className={props.destructive ? 'danger' : ''} disabled={props.disabled} onClick={() => setOpen(true)}>
        {props.label}
      </button>
      <ConfirmModal
        open={open} title={props.confirmTitle}
        body={
          <>
            {props.confirmBody && <div style={{ fontSize: 14 }}>{props.confirmBody}</div>}
            {m.isError && <div className="error" style={{ marginTop: 12 }}>{apiErrorMessage(m.error)}</div>}
          </>
        }
        confirmLabel={props.label}
        destructive={props.destructive}
        loading={m.isPending}
        onConfirm={() => m.mutate()}
        onCancel={() => setOpen(false)}
      />
    </>
  );
}

function OpenDisputeFlow({ orderId, onDone }: { orderId: number; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const m = useMutation({
    mutationFn: () => ordersApi.openDispute(orderId, reason),
    onSuccess: () => { setOpen(false); setReason(''); onDone(); },
  });
  return (
    <>
      <button className="secondary" onClick={() => setOpen(true)}>Открыть спор</button>
      <ConfirmModal
        open={open} title="Открыть спор"
        confirmLabel="Отправить"
        loading={m.isPending}
        onConfirm={() => reason.trim() && m.mutate()}
        onCancel={() => setOpen(false)}
        body={
          <div className="stack">
            <p className="soft" style={{ margin: 0, fontSize: 14 }}>
              Будут назначены три проверенных мастера-судьи. Решение большинством голосов окончательно.
            </p>
            <textarea rows={4} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="В чём проблема?" />
            {m.isError && <div className="error">{apiErrorMessage(m.error, 'Не удалось открыть спор.')}</div>}
          </div>
        }
      />
    </>
  );
}
