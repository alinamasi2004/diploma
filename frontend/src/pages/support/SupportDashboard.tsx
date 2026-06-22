import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { supportApi, disputesApi } from '@/api/endpoints';

export function SupportDashboard() {
  const inc = useQuery({
    queryKey: ['incidents'],
    queryFn: () => supportApi.incidents().then((r) => r.data),
  });
  const disp = useQuery({
    queryKey: ['disputes'],
    queryFn: () => disputesApi.list().then((r) => r.data),
  });

  const openCount = inc.data?.results.filter((i) => i.status === 'open').length || 0;
  const inReviewCount = inc.data?.results.filter((i) => i.status === 'in_review').length || 0;
  const disputeCount = disp.data?.results.filter((d) => d.status === 'voting' || d.status === 'opened').length || 0;

  return (
    <div>
      <div className="header">
        <div>
          <h1>Панель поддержки</h1>
          <div className="muted">Обзор открытых обращений и спорных заказов.</div>
        </div>
      </div>

      <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
        <Link to="/support/incidents" className={`stat-tile ${openCount ? 'alert' : ''}`}>
          <div className="stat-label">🚨 Открытые экстренные</div>
          <div className="stat-value">{openCount}</div>
        </Link>
        <Link to="/support/incidents" className="stat-tile">
          <div className="stat-label">В работе</div>
          <div className="stat-value">{inReviewCount}</div>
        </Link>
        <Link to="/support/disputes" className="stat-tile">
          <div className="stat-label">⚖️ Активные споры</div>
          <div className="stat-value">{disputeCount}</div>
        </Link>
        <Link to="/support/action-log" className="stat-tile">
          <div className="stat-label">📜 Журнал действий</div>
          <div className="stat-value" style={{ fontSize: 18, marginTop: 12, color: 'var(--primary)' }}>Открыть →</div>
        </Link>
      </div>
    </div>
  );
}
