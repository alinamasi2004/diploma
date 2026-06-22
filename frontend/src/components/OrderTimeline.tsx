import type { OrderStatus, UserRole } from '@/types';
import {
  ORDER_TIMELINE_CUSTOMER,
  ORDER_TIMELINE_MASTER,
  ORDER_TIMELINE_SUPPORT,
} from '@/utils/labels';

interface Props {
  current: OrderStatus;
  role: UserRole;
}

/**
 * Линейный таймлайн с шагами, зависящими от роли:
 * - заказчик видит свой путь (опубликован → мастер согласился → оплата → ...)
 * - мастер видит свой (принят → ожидает оплаты → можно начинать → ...)
 * - поддержка видит полный технический путь
 *
 * Побочные ветви (спор/экстренное/возврат/отмена) — отдельным баннером.
 */
export function OrderTimeline({ current, role }: Props) {
  const steps =
    role === 'master'   ? ORDER_TIMELINE_MASTER   :
    role === 'support'  ? ORDER_TIMELINE_SUPPORT  :
                          ORDER_TIMELINE_CUSTOMER;

  const sideBranch =
    current === 'dispute_opened'    ? 'Заказ перешёл в спор'                  :
    current === 'emergency_flagged' ? 'Открыто экстренное обращение'          :
    current === 'resolved_paid'     ? 'Спор разрешён: выплата мастеру'        :
    current === 'resolved_partial'  ? 'Спор разрешён: частичный возврат'      :
    current === 'resolved_refund'   ? 'Возврат заказчику'                     :
    current === 'cancelled'         ? 'Заказ отменён'                         :
    current === 'blocked'           ? 'Заказ заблокирован'                    :
    null;

  // Найдём индекс текущего шага среди этапов роли
  const idx = steps.findIndex((s) => s.status === current);

  return (
    <div className="card" style={{ padding: 20 }}>
      <h3 style={{ margin: 0, marginBottom: 16 }}>Этапы заказа</h3>
      <div style={{ display: 'flex', alignItems: 'flex-start', overflowX: 'auto', paddingBottom: 4 }}>
        {steps.map((step, i) => {
          const reached = idx >= 0 && i <= idx;
          const isCurrent = idx === i;
          return (
            <div key={step.status} style={{ display: 'flex', alignItems: 'center', flex: '0 0 auto' }}>
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', minWidth: 110 }}>
                <div
                  style={{
                    width: 32, height: 32, borderRadius: '50%',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    background: reached ? 'var(--primary)' : 'var(--bg)',
                    color: reached ? '#fff' : 'var(--text-muted)',
                    border: `2px solid ${reached ? 'var(--primary)' : 'var(--border-strong)'}`,
                    fontWeight: 700, fontSize: 13,
                    boxShadow: isCurrent ? '0 0 0 4px var(--primary-translucent)' : 'none',
                  }}
                >
                  {reached ? '✓' : i + 1}
                </div>
                <div
                  style={{
                    marginTop: 8, textAlign: 'center', fontSize: 12,
                    color: isCurrent ? 'var(--primary-dark)' : reached ? 'var(--text)' : 'var(--text-muted)',
                    fontWeight: isCurrent ? 700 : 500,
                    lineHeight: 1.3,
                  }}
                >
                  {step.label}
                </div>
              </div>
              {i < steps.length - 1 && (
                <div
                  style={{
                    flex: 1, height: 2,
                    background: i < idx ? 'var(--primary)' : 'var(--border-strong)',
                    margin: '15px 4px 0',
                    minWidth: 20,
                  }}
                />
              )}
            </div>
          );
        })}
      </div>
      {sideBranch && (
        <div className="banner banner-warning" style={{ marginTop: 16, marginBottom: 0 }}>
          {sideBranch}
        </div>
      )}
    </div>
  );
}
