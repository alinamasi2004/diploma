import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { reviewsApi } from '@/api/endpoints';

interface Props {
  orderId: number;
  onDone?: () => void;
}

export function ReviewForm({ orderId, onDone }: Props) {
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const qc = useQueryClient();

  const m = useMutation({
    mutationFn: () => reviewsApi.submit(orderId, rating, comment),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['reviews', orderId] });
      qc.invalidateQueries({ queryKey: ['order', orderId] });
      onDone?.();
    },
  });

  return (
    <form
      className="card stack"
      onSubmit={(e) => {
        e.preventDefault();
        m.mutate();
      }}
    >
      <h3 style={{ margin: 0 }}>Оставить отзыв</h3>
      <div>
        <label style={{ marginBottom: 8 }}>Оценка</label>
        <div className="row" style={{ gap: 6, alignItems: 'center' }}>
          {[1, 2, 3, 4, 5].map((n) => (
            <button
              key={n}
              type="button"
              className={rating >= n ? '' : 'secondary'}
              onClick={() => setRating(n)}
              aria-label={`${n} звёзд`}
              style={{ width: 44, padding: '8px 0', fontSize: 18 }}
            >
              ★
            </button>
          ))}
          <span className="muted" style={{ marginLeft: 10 }}>{rating} из 5</span>
        </div>
      </div>
      <label>
        Комментарий (необязательно)
        <textarea
          rows={3}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Поделитесь впечатлениями"
        />
      </label>
      <div className="muted">
        Отзывы скрыты до тех пор, пока обе стороны не оставят свой, либо пока не пройдёт срок автопубликации.
      </div>
      <button type="submit" disabled={m.isPending}>
        {m.isPending ? 'Отправляем…' : 'Отправить отзыв'}
      </button>
      {m.isSuccess && <div className="banner banner-success">Отзыв отправлен.</div>}
      {m.isError && (
        <div className="error">
          {(m.error as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error?.message
            || 'Не удалось отправить.'}
        </div>
      )}
    </form>
  );
}
