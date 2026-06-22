import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { categoriesApi, profileApi } from '@/api/endpoints';
import { MapPicker } from '@/components/MapPicker';
import { apiErrorMessage } from '@/utils/labels';

export function MasterProfilePage() {
  const qc = useQueryClient();
  const cats = useQuery({ queryKey: ['categories'], queryFn: () => categoriesApi.list().then((r) => r.data) });
  const profile = useQuery({ queryKey: ['master-me'], queryFn: () => profileApi.master().then((r) => r.data) });

  const [form, setForm] = useState({
    work_radius_km: 10,
    base_address: '',
    base_lat: 55.7558,
    base_lng: 37.6173,
    bio: '',
    is_available: true,
    categories_ids: [] as number[],
  });

  useEffect(() => {
    if (profile.data) {
      setForm((f) => ({
        ...f,
        work_radius_km: profile.data!.work_radius_km,
        base_address: profile.data!.base_address,
        base_lat: profile.data!.latitude ?? f.base_lat,
        base_lng: profile.data!.longitude ?? f.base_lng,
        bio: profile.data!.bio,
        is_available: profile.data!.is_available,
        categories_ids: profile.data!.categories.map((c) => c.id),
      }));
    }
  }, [profile.data]);

  const save = useMutation({
    mutationFn: () => profileApi.updateMaster(form),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['master-me'] }),
  });

  const toggleCat = (id: number) =>
    setForm((f) => ({
      ...f,
      categories_ids: f.categories_ids.includes(id)
        ? f.categories_ids.filter((x) => x !== id)
        : [...f.categories_ids, id],
    }));

  return (
    <div>
      <h1>Профиль мастера</h1>
      <p className="muted" style={{ marginBottom: 20 }}>
        Эта точка используется для поиска заказов рядом с вами.
      </p>

      {profile.data && !profile.data.is_configured && (
        <div className="banner banner-warning">
          ⚠ Профиль не настроен. Укажите категории, базовую точку и радиус — без этого вы не будете видеть заказы.
        </div>
      )}
      {profile.data?.is_verified && (
        <div className="banner banner-success">✓ Профиль верифицирован</div>
      )}

      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <div className="card stack">
          <label>
            О себе
            <textarea
              value={form.bio}
              onChange={(e) => setForm({ ...form, bio: e.target.value })}
              rows={3}
              placeholder="Опыт работы, специализация, особенности"
            />
          </label>
          <label>
            <input
              type="checkbox"
              checked={form.is_available}
              onChange={(e) => setForm({ ...form, is_available: e.target.checked })}
            />
            Доступен для новых заказов
          </label>
        </div>

        <div className="card stack">
          <h3 style={{ margin: 0 }}>Базовая точка работы</h3>
          <div className="muted">
            Найдите ваш адрес в поиске или кликните по карте. Заказы за пределами круга радиуса не показываются.
          </div>
          <MapPicker
            lat={form.base_lat}
            lng={form.base_lng}
            radiusKm={form.work_radius_km}
            onPick={(lat, lng) => setForm({ ...form, base_lat: lat, base_lng: lng })}
            showSearch
            onAddressFound={(address, lat, lng) =>
              setForm((f) => ({
                ...f,
                base_lat: lat,
                base_lng: lng,
                base_address: f.base_address || address,
              }))
            }
            height={360}
          />
          <label>
            Базовый адрес (текстом)
            <input
              value={form.base_address}
              onChange={(e) => setForm({ ...form, base_address: e.target.value })}
              placeholder="Москва"
            />
          </label>
          <label>
            Радиус работы: <strong>{form.work_radius_km} км</strong>
            <input
              type="range" min={1} max={50} value={form.work_radius_km}
              onChange={(e) => setForm({ ...form, work_radius_km: parseInt(e.target.value, 10) })}
            />
          </label>
        </div>

        <div className="card stack">
          <h3 style={{ margin: 0 }}>Категории услуг</h3>
          <div className="muted">Выберите те категории, по которым готовы принимать заказы.</div>
          <div className="row wrap" style={{ gap: 8 }}>
            {cats.data?.map((c) => {
              const active = form.categories_ids.includes(c.id);
              return (
                <button
                  key={c.id} type="button"
                  className={`chip ${active ? 'active' : ''}`}
                  onClick={() => toggleCat(c.id)}
                >
                  {c.name}
                </button>
              );
            })}
          </div>
        </div>

        <button type="submit" disabled={save.isPending}>
          {save.isPending ? 'Сохраняем…' : 'Сохранить'}
        </button>
        {save.isSuccess && <div className="banner banner-success">Сохранено.</div>}
        {save.isError && <div className="error">{apiErrorMessage(save.error, 'Не удалось сохранить.')}</div>}
      </form>
    </div>
  );
}
