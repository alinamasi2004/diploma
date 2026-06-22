import { Link, Navigate } from 'react-router-dom';
import { useAuth } from '@/store/auth';

const POPULAR = [
  { icon: '🧹', name: 'Уборка' },
  { icon: '🔧', name: 'Сантехника' },
  { icon: '⚡', name: 'Электрика' },
  { icon: '🛠️', name: 'Ремонт' },
  { icon: '🚚', name: 'Доставка' },
  { icon: '🔩', name: 'Мелкий бытовой ремонт' },
];

const STEPS = [
  { n: 1, title: 'Опишите задачу',         body: 'Укажите категорию, что нужно сделать и сколько готовы заплатить.' },
  { n: 2, title: 'Выберите место на карте', body: 'Отметьте точку прямо на карте — координаты подставятся автоматически.' },
  { n: 3, title: 'Мастер принимает заказ',  body: 'Заказ увидят мастера в вашем районе. Принявший получит точный адрес.' },
  { n: 4, title: 'Оплата защищена',         body: 'Деньги замораживаются на эскроу и переходят мастеру после вашего подтверждения.' },
];

const ADVANTAGES = [
  { icon: '🔒', title: 'Адрес скрыт',     body: 'Полный адрес виден только после того, как мастер принимает заказ.' },
  { icon: '📍', title: 'Поиск по радиусу', body: 'Мастера видят только заказы в радиусе своей работы.' },
  { icon: '💬', title: 'Чат и уведомления', body: 'Общайтесь в чате заказа и получайте уведомления в реальном времени.' },
  { icon: '⚖️', title: 'Спор и поддержка', body: 'Если что-то пошло не так — открывайте спор или экстренное обращение.' },
  { icon: '📜', title: 'Журнал действий',  body: 'Все действия поддержки фиксируются — никаких скрытых решений.' },
];

export function HomePage() {
  const user = useAuth((s) => s.user);
  if (user) return <Navigate to={`/${user.role}`} replace />;

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg)' }}>
      <div style={{ maxWidth: 1100, margin: '0 auto', padding: '24px 24px 48px' }}>
        {/* Header */}
        <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 32 }}>
          <div>
            <div style={{ fontSize: 22, fontWeight: 800, color: 'var(--primary-dark)', letterSpacing: '-0.02em' }}>
              HomeService
            </div>
            <div className="muted">Бытовые услуги · защищённая сделка</div>
          </div>
          <div className="row">
            <Link to="/login"><button className="secondary">Войти</button></Link>
            <Link to="/register"><button>Начать</button></Link>
          </div>
        </header>

        {/* Hero */}
        <section className="hero">
          <h1>Найдите мастера <span style={{ color: 'var(--primary)' }}>рядом с вами</span></h1>
          <p>
            Создайте заказ, выберите точку на карте, а мастер в вашем районе примет работу.
            Оплата защищена до подтверждения выполнения.
          </p>
          <div className="row wrap" style={{ marginTop: 24, gap: 12 }}>
            <Link to="/register?role=customer"><button>Создать заказ</button></Link>
            <Link to="/register?role=master"><button className="secondary">Стать мастером</button></Link>
          </div>
        </section>

        {/* Популярные услуги */}
        <section style={{ marginBottom: 40 }}>
          <h2 style={{ marginBottom: 16 }}>Популярные услуги</h2>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
            {POPULAR.map((p) => (
              <div key={p.name} className="card" style={{ textAlign: 'center', padding: 20 }}>
                <div style={{ fontSize: 32, marginBottom: 8 }}>{p.icon}</div>
                <strong>{p.name}</strong>
              </div>
            ))}
          </div>
        </section>

        {/* Как это работает */}
        <section style={{ marginBottom: 40 }}>
          <h2 style={{ marginBottom: 16 }}>Как это работает</h2>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
            {STEPS.map((s) => (
              <div key={s.n} className="card">
                <div style={{
                  width: 36, height: 36, borderRadius: '50%',
                  background: 'var(--primary)', color: '#fff',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontWeight: 800, fontSize: 16, marginBottom: 12,
                }}>{s.n}</div>
                <strong style={{ display: 'block', marginBottom: 6 }}>{s.title}</strong>
                <div className="muted">{s.body}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Преимущества */}
        <section style={{ marginBottom: 40 }}>
          <h2 style={{ marginBottom: 16 }}>Почему это безопасно</h2>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
            {ADVANTAGES.map((a) => (
              <div key={a.title} className="feature">
                <div className="feature-icon">{a.icon}</div>
                <strong>{a.title}</strong>
                <div className="muted">{a.body}</div>
              </div>
            ))}
          </div>
        </section>

        <footer style={{ borderTop: '1px solid var(--border)', paddingTop: 24, color: 'var(--text-muted)', fontSize: 13 }}>
          Демо: <code>+70000000001</code> — заказчик, <code>+70000000002</code> — мастер, <code>+70000000003</code> — поддержка. Коды OTP в логах backend.
        </footer>
      </div>
    </div>
  );
}
