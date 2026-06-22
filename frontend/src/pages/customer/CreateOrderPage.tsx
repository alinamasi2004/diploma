import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation } from '@tanstack/react-query';
import { categoriesApi, ordersApi } from '@/api/endpoints';
import { MapPicker } from '@/components/MapPicker';
import { apiErrorMessage } from '@/utils/labels';

export function CreateOrderPage() {
  const cats = useQuery({ queryKey: ['categories'], queryFn: () => categoriesApi.list().then((r) => r.data) });
  const nav = useNavigate();

  const [form, setForm] = useState({
    category_id: 0,
    title: '',
    description: '',
    address_full: '',
    address_public_area: '',
    latitude: 55.7558,
    longitude: 37.6173,
    price: '',
  });

  const mut = useMutation({
    mutationFn: () => ordersApi.create({ ...form, category_id: Number(form.category_id) }),
    onSuccess: (resp) => nav(`/customer/orders/${resp.data.id}`),
  });

  return (
    <div>
      <h1>Создание заказа</h1>
      <p className="muted" style={{ marginBottom: 20 }}>
        Опишите задачу и отметьте место на карте. До принятия заказа мастеру будет виден только примерный район.
      </p>

      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          mut.mutate();
        }}
      >
        <div className="card stack">
          <h3 style={{ margin: 0 }}>Что нужно сделать</h3>
          <label>
            Категория услуги
            <select
              value={form.category_id || ''}
              onChange={(e) => setForm({ ...form, category_id: Number(e.target.value) })}
              required
            >
              <option value="">— выберите —</option>
              {cats.data?.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </label>
          <label>
            Заголовок
            <input
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Например: Уборка квартиры"
              required
            />
          </label>
          <label>
            Описание задачи
            <textarea
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              rows={4}
              placeholder="Что нужно сделать, особенности, пожелания"
              required
            />
          </label>
          <label>
            Бюджет (₽)
            <input
              value={form.price}
              onChange={(e) => setForm({ ...form, price: e.target.value })}
              placeholder="3000.00"
              inputMode="decimal"
              required
            />
          </label>
        </div>

        <div className="card stack">
          <h3 style={{ margin: 0 }}>Место выполнения</h3>
          <div className="muted">
            Найдите ваш адрес в поиске или кликните по карте. До принятия заказа мастеру будет виден только примерный район.
          </div>
          <MapPicker
            lat={form.latitude}
            lng={form.longitude}
            onPick={(lat, lng) => setForm({ ...form, latitude: lat, longitude: lng })}
            showSearch
            onAddressFound={(address, lat, lng) =>
              setForm((f) => ({
                ...f,
                latitude: lat,
                longitude: lng,
                address_full: f.address_full || address,
              }))
            }
            height={360}
          />
          <label>
            Полный адрес (увидит только назначенный мастер)
            <input
              value={form.address_full}
              onChange={(e) => setForm({ ...form, address_full: e.target.value })}
              placeholder="ул. Тверская, д. 7, кв. 42"
              required
            />
          </label>
          <label>
            Район / общее место (виден всем мастерам)
            <input
              value={form.address_public_area}
              onChange={(e) => setForm({ ...form, address_public_area: e.target.value })}
              placeholder="Тверской район"
            />
          </label>
        </div>

        <button type="submit" disabled={mut.isPending}>
          {mut.isPending ? 'Публикуем…' : 'Опубликовать заказ'}
        </button>
        {mut.isError && <div className="error">{apiErrorMessage(mut.error, 'Не удалось создать заказ.')}</div>}
      </form>
    </div>
  );
}
