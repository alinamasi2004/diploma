import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { ordersApi } from '@/api/endpoints';
import { ConfirmModal } from './ConfirmModal';
import type { EmergencyPriority } from '@/types';

interface Props {
  orderId: number;
  onDone?: () => void;
}

export function EmergencyButton({ orderId, onDone }: Props) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState('');
  const [priority, setPriority] = useState<EmergencyPriority>('critical');

  const m = useMutation({
    mutationFn: () => ordersApi.emergency(orderId, reason, priority),
    onSuccess: () => {
      setOpen(false);
      setReason('');
      onDone?.();
    },
  });

  return (
    <>
      <button className="danger" onClick={() => setOpen(true)}>🚨 Экстренная ситуация</button>
      <ConfirmModal
        open={open}
        title="Экстренное обращение"
        confirmLabel="Отправить в поддержку"
        destructive
        loading={m.isPending}
        onConfirm={() => reason.trim() && m.mutate()}
        onCancel={() => setOpen(false)}
        body={
          <div className="stack">
            <p className="soft" style={{ margin: 0, fontSize: 14 }}>
              Используйте только в серьёзных ситуациях: агрессия, отказ покинуть помещение, мошенничество,
              порча имущества или угроза вашей безопасности. Поддержка получит обращение немедленно,
              а платёж по заказу будет заморожен до решения.
            </p>
            <label>
              Что произошло?
              <textarea
                rows={4}
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Опишите ситуацию"
                autoFocus
              />
            </label>
            <label>
              Приоритет
              <select value={priority} onChange={(e) => setPriority(e.target.value as EmergencyPriority)}>
                <option value="critical">Критический (есть угроза)</option>
                <option value="high">Высокий</option>
                <option value="normal">Обычный</option>
              </select>
            </label>
            {m.isError && (
              <div className="error">
                {(m.error as { response?: { data?: { error?: { message?: string } } } })?.response?.data?.error?.message
                  || 'Не удалось отправить.'}
              </div>
            )}
          </div>
        }
      />
    </>
  );
}
