import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

interface Props {
  icon?: string;
  title: string;
  description?: ReactNode;
  actionLabel?: string;
  actionTo?: string;
  onAction?: () => void;
}

export function EmptyState({ icon = '📭', title, description, actionLabel, actionTo, onAction }: Props) {
  return (
    <div className="card" style={{ textAlign: 'center', padding: '40px 24px' }}>
      <div style={{ fontSize: 40, marginBottom: 12 }}>{icon}</div>
      <h3 style={{ margin: 0, marginBottom: 8 }}>{title}</h3>
      {description && (
        <div className="muted" style={{ maxWidth: 420, margin: '0 auto 16px' }}>
          {description}
        </div>
      )}
      {actionLabel && actionTo && (
        <Link to={actionTo}><button>{actionLabel}</button></Link>
      )}
      {actionLabel && onAction && !actionTo && (
        <button onClick={onAction}>{actionLabel}</button>
      )}
    </div>
  );
}
