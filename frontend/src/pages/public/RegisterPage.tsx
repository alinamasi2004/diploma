import { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/store/auth';
import { formatPhoneRu, normalizePhoneRu, isValidRuPhone } from '@/utils/phone';
import type { UserRole } from '@/types';

type Step = 'role' | 'phone' | 'code';

export function RegisterPage() {
  const [params] = useSearchParams();
  const initialRole = (params.get('role') as UserRole | null) || null;

  const [role, setRole] = useState<UserRole | null>(
    initialRole === 'customer' || initialRole === 'master' ? initialRole : null,
  );
  const [step, setStep] = useState<Step>(initialRole ? 'phone' : 'role');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [devCode, setDevCode] = useState<string | null>(null);

  const requestOtp = useAuth((s) => s.requestOtp);
  const verifyOtp = useAuth((s) => s.verifyOtp);
  const loading = useAuth((s) => s.loading);
  const error = useAuth((s) => s.error);
  const nav = useNavigate();

  const pickRole = (r: UserRole) => {
    setRole(r);
    setStep('phone');
  };

  const submitPhone = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isValidRuPhone(phone)) return;
    const dev = await requestOtp(normalizePhoneRu(phone));
    setDevCode(dev);
    setStep('code');
  };

  const submitCode = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!role) return;
    const user = await verifyOtp(normalizePhoneRu(phone), code, role);
    nav(`/${user.role}`, { replace: true });
  };

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <Link to="/" className="auth-back">← HomeService</Link>
        <h1>Регистрация</h1>

        {step === 'role' && (
          <div className="stack">
            <p className="soft" style={{ marginTop: 0 }}>Выберите, как вы будете использовать сервис.</p>
            <RoleOption
              emoji="🏠" title="Я заказчик"
              body="Публикую задачи, оплачиваю их в эскроу и получаю выполненную работу."
              onClick={() => pickRole('customer')}
            />
            <RoleOption
              emoji="🔧" title="Я мастер"
              body="Беру заказы в моём районе по выбранным категориям. Для получения заказов нужно заполнить профиль."
              onClick={() => pickRole('master')}
            />
            <div className="muted" style={{ textAlign: 'center', marginTop: 8 }}>
              Уже есть аккаунт? <Link to="/login">Войти</Link>
            </div>
            <div className="muted" style={{ textAlign: 'center', fontSize: 12 }}>
              Учётные записи поддержки создаются администратором.
            </div>
          </div>
        )}

        {step === 'phone' && role && (
          <form onSubmit={submitPhone} className="stack">
            <div className="banner banner-info" style={{ margin: 0 }}>
              Роль: <strong>{role === 'customer' ? 'заказчик' : 'мастер'}</strong>
              <button
                type="button" className="ghost"
                style={{ marginLeft: 12, padding: '2px 8px', fontSize: 13 }}
                onClick={() => setStep('role')}
              >
                изменить
              </button>
            </div>
            <label>
              Номер телефона (российский)
              <input
                value={phone}
                onChange={(e) => setPhone(formatPhoneRu(e.target.value))}
                onFocus={() => { if (!phone) setPhone('+7 '); }}
                placeholder="+7 (999) 123-45-67"
                inputMode="tel"
                maxLength={18}
                required
                autoFocus
              />
            </label>
            <button type="submit" disabled={loading || !isValidRuPhone(phone)}>
              {loading ? 'Отправляем…' : 'Получить код'}
            </button>
            {error && <div className="error">{error}</div>}
          </form>
        )}

        {step === 'code' && (
          <form onSubmit={submitCode} className="stack">
            <div className="banner banner-info" style={{ margin: 0 }}>
              Код отправлен на {normalizePhoneRu(phone)}
            </div>
            <label>
              Одноразовый код
              <input
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder="1234"
                required
                autoFocus
                inputMode="numeric"
              />
            </label>
            {devCode && (
              <div className="muted">
                Тестовый режим, код: <code>{devCode}</code>
              </div>
            )}
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <button type="button" className="secondary" onClick={() => setStep('phone')}>Назад</button>
              <button type="submit" disabled={loading}>
                {loading ? 'Создаём…' : 'Создать аккаунт'}
              </button>
            </div>
            {error && <div className="error">{error}</div>}
          </form>
        )}
      </div>
    </div>
  );
}

function RoleOption({ emoji, title, body, onClick }: { emoji: string; title: string; body: string; onClick: () => void }) {
  return (
    <button
      type="button"
      className="card secondary"
      style={{ textAlign: 'left', width: '100%', padding: 18 }}
      onClick={onClick}
    >
      <div style={{ fontSize: 28, marginBottom: 8 }}>{emoji}</div>
      <strong style={{ display: 'block', marginBottom: 6, fontSize: 15 }}>{title}</strong>
      <div className="muted">{body}</div>
    </button>
  );
}
