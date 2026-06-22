import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { disputesApi } from '@/api/endpoints';
import { useAuth } from '@/store/auth';
import { EmptyState } from '@/components/EmptyState';
import type { DisputeResolution, Dispute } from '@/types';

const RESOLUTION_LABEL: Record<DisputeResolution, string> = {
  pay_master: 'Выплатить мастеру',
  partial_refund: 'Частичный возврат',
  full_refund: 'Полный возврат',
};

export function JudgeDisputesPage() {
  const user = useAuth((s) => s.user)!;
  const { data, isLoading } = useQuery({
    queryKey: ['disputes'],
    queryFn: () => disputesApi.list().then((r) => r.data),
  });

  if (isLoading) return <div className="muted">Загружаем…</div>;

  const pending = (data?.results || []).filter((d) =>
    d.judges.some((j) => j.master_id === user.id && j.vote === null),
  );
  const completed = (data?.results || []).filter((d) =>
    d.judges.some((j) => j.master_id === user.id && j.vote !== null),
  );

  return (
    <div>
      <h1>Арбитраж</h1>
      <p className="muted" style={{ marginBottom: 20 }}>
        Здесь отображаются споры, по которым вы назначены судьёй. Решение принимается большинством голосов трёх судей.
      </p>

      <h2>Ожидают вашего голоса</h2>
      {pending.length === 0 && (
        <EmptyState icon="⚖️" title="Споров для голосования нет"
          description="Если вас назначат судьёй по новому спору — он появится здесь." />
      )}
      {pending.map((d) => <DisputeCard key={d.id} dispute={d} />)}

      <h2 style={{ marginTop: 32 }}>Уже проголосовано</h2>
      {completed.length === 0 && <div className="muted">—</div>}
      {completed.map((d) => <DisputeCard key={d.id} dispute={d} readonly />)}
    </div>
  );
}

function DisputeCard({ dispute, readonly }: { dispute: Dispute; readonly?: boolean }) {
  const qc = useQueryClient();
  const [comment, setComment] = useState('');
  const m = useMutation({
    mutationFn: (vote: DisputeResolution) => disputesApi.vote(dispute.id, vote, comment),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['disputes'] }),
  });

  const statusLabel =
    dispute.status === 'voting' ? 'голосование' :
    dispute.status === 'resolved' ? 'решено' :
    dispute.status === 'opened' ? 'открыт' : 'отменён';

  return (
    <div className="card stack">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <strong>Спор № {dispute.id} · заказ № {dispute.order_id}</strong>
        <span className="badge" style={{ background: 'var(--primary-subtle)', color: 'var(--primary-dark)' }}>{statusLabel}</span>
      </div>
      <div>{dispute.reason}</div>
      {dispute.comment && <div className="muted">{dispute.comment}</div>}
      {dispute.resolution && (
        <div className="banner banner-info" style={{ margin: 0 }}>
          Решение: <strong>{RESOLUTION_LABEL[dispute.resolution]}</strong>
        </div>
      )}
      {!readonly && dispute.status === 'voting' && (
        <>
          <textarea
            placeholder="Комментарий (необязательно)"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            rows={2}
          />
          <div className="row wrap" style={{ gap: 8 }}>
            <button onClick={() => m.mutate('pay_master')} disabled={m.isPending}>Выплатить мастеру</button>
            <button className="secondary" onClick={() => m.mutate('partial_refund')} disabled={m.isPending}>Частичный возврат</button>
            <button className="danger" onClick={() => m.mutate('full_refund')} disabled={m.isPending}>Полный возврат</button>
          </div>
          {m.isError && <div className="error">Не удалось проголосовать.</div>}
        </>
      )}
    </div>
  );
}
