import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { EmptyState } from '@/components/EmptyState';
import { notificationsApi, reviewsApi } from '@/api/endpoints';

export function NotificationsPage() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => notificationsApi.list().then((r) => r.data),
    refetchInterval: 15000,
  });
  const read = useMutation({
    mutationFn: (id: number) => notificationsApi.read(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });
  const readAll = useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  });

  if (isLoading) return <div className="muted">Загружаем…</div>;

  const unreadCount = data?.results.filter((n) => !n.is_read).length || 0;

  return (
    <div>
      <div className="header">
        <h1>Уведомления</h1>
        {unreadCount > 0 && (
          <button className="secondary" onClick={() => readAll.mutate()}>
            Отметить все как прочитанные ({unreadCount})
          </button>
        )}
      </div>

      {data?.results.length === 0 && (
        <EmptyState icon="🔔" title="Уведомлений нет"
          description="Здесь появятся сообщения о статусе ваших заказов." />
      )}
      {data?.results.map((n) => (
        <div key={n.id} className="card" style={{ opacity: n.is_read ? 0.7 : 1, borderLeft: n.is_read ? undefined : '3px solid var(--primary)' }}>
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <strong>{n.title}</strong>
            <span className="muted">{new Date(n.created_at).toLocaleString('ru-RU')}</span>
          </div>
          {n.body && <div style={{ marginTop: 8 }}>{n.body}</div>}
          {!n.is_read && (
            <button className="ghost" style={{ marginTop: 8 }} onClick={() => read.mutate(n.id)}>
              Прочитано
            </button>
          )}
        </div>
      ))}
    </div>
  );
}

export function ReviewPage() {
  const { orderId } = useParams();
  const nav = useNavigate();
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const submit = useMutation({
    mutationFn: () => reviewsApi.submit(Number(orderId), rating, comment),
    onSuccess: () => nav(-1),
  });

  return (
    <div>
      <h1>Оставить отзыв</h1>
      <form
        className="card stack"
        onSubmit={(e) => {
          e.preventDefault();
          submit.mutate();
        }}
      >
        <div>
          <label style={{ marginBottom: 8 }}>Оценка</label>
          <div className="row" style={{ gap: 6 }}>
            {[1, 2, 3, 4, 5].map((n) => (
              <button
                key={n}
                type="button"
                className={rating >= n ? '' : 'secondary'}
                onClick={() => setRating(n)}
                style={{ width: 44, padding: '8px 0', fontSize: 18 }}
              >
                ★
              </button>
            ))}
            <span className="muted" style={{ marginLeft: 10 }}>{rating} из 5</span>
          </div>
        </div>
        <label>
          Комментарий
          <textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={4} />
        </label>
        <button type="submit" disabled={submit.isPending}>
          {submit.isPending ? 'Отправляем…' : 'Отправить отзыв'}
        </button>
        <div className="muted">Отзывы скрыты, пока обе стороны не оставят свой.</div>
        {submit.isError && (
          <div className="error">
            {(submit.error as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error?.message
              || 'Не удалось отправить.'}
          </div>
        )}
      </form>
    </div>
  );
}
