import type { ReactNode } from 'react';

interface Props {
  open: boolean;
  title: string;
  body?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  destructive?: boolean;
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmModal({
  open, title, body,
  confirmLabel = 'Подтвердить', cancelLabel = 'Отмена',
  destructive = false, loading = false,
  onConfirm, onCancel,
}: Props) {
  if (!open) return null;
  return (
    <div className="modal-backdrop" onClick={onCancel}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <h3 style={{ marginTop: 0 }}>{title}</h3>
        {body && <div style={{ marginBottom: 20 }}>{body}</div>}
        <div className="row" style={{ justifyContent: 'flex-end' }}>
          <button className="secondary" onClick={onCancel} disabled={loading}>{cancelLabel}</button>
          <button className={destructive ? 'danger' : ''} onClick={onConfirm} disabled={loading}>
            {loading ? '…' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
