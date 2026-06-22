import { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '@/store/auth';
import { formatPhoneRu, normalizePhoneRu, isValidRuPhone } from '@/utils/phone';

type Step = 'phone' | 'code';

export function LoginPage() {
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [step, setStep] = useState<Step>('phone');
  const [devCode, setDevCode] = useState<string | null>(null);

  const requestOtp = useAuth((s) => s.requestOtp);
  const verifyOtp = useAuth((s) => s.verifyOtp);
  const loading = useAuth((s) => s.loading);
  const error = useAuth((s) => s.error);

  const nav = useNavigate();
  const loc = useLocation() as { state?: { from?: string } };

  const submitPhone = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isValidRuPhone(phone)) return;
    const dev = await requestOtp(normalizePhoneRu(phone));
    setDevCode(dev);
    setStep('code');
  };

  const submitCode = async (e: React.FormEvent) => {
    e.preventDefault();
    const user = await verifyOtp(normalizePhoneRu(phone), code, 'customer');
    const redirect = loc.state?.from || `/${user.role}`;
    nav(redirect, { replace: true });
  };

  return (
    <div className="auth-wrap">
      <div className="auth-card">
        <Link to="/" className="auth-back">← HomeService</Link>
        <h1>Вход</h1>
        <p className="soft" style={{ marginTop: 0, marginBottom: 24 }}>
          Введите номер телефона, который вы указали при регистрации.
        </p>

        {step === 'phone' && (
          <form onSubmit={submitPhone} className="stack">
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
            <div className="muted" style={{ textAlign: 'center', marginTop: 8 }}>
              Ещё нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
            </div>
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
              <button type="button" className="secondary" onClick={() => setStep('phone')}>
                Назад
              </button>
              <button type="submit" disabled={loading}>
                {loading ? 'Проверяем…' : 'Войти'}
              </button>
            </div>
            {error && <div className="error">{error}</div>}
          </form>
        )}
      </div>
    </div>
  );
}
