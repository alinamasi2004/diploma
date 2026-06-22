import { useState, useRef, useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { chatApi } from '@/api/endpoints';
import { useWebSocket } from '@/hooks/useWebSocket';
import { useAuth } from '@/store/auth';
import type { Message } from '@/types';

interface Props {
  orderId: number;
}

export function ChatPanel({ orderId }: Props) {
  const me = useAuth((s) => s.user);
  const qc = useQueryClient();

  const roomQ = useQuery({
    queryKey: ['chat-room', orderId],
    queryFn: () => chatApi.forOrder(orderId).then((r) => r.data),
    retry: false,
  });

  const historyQ = useQuery({
    queryKey: ['chat-messages', orderId],
    queryFn: () => chatApi.messages(roomQ.data!.id).then((r) => r.data),
    enabled: !!roomQ.data,
  });

  const [liveMessages, setLiveMessages] = useState<Message[]>([]);
  const seenIds = useRef<Set<number>>(new Set());

  const { status, send } = useWebSocket(
    roomQ.data ? `/ws/orders/${orderId}/chat/` : null,
    {
      enabled: !!roomQ.data,
      onMessage: (data) => {
        const msg = data as Message;
        if (!msg || seenIds.current.has(msg.id)) return;
        seenIds.current.add(msg.id);
        setLiveMessages((prev) => [...prev, msg]);
      },
    },
  );

  useEffect(() => {
    historyQ.data?.forEach((m) => seenIds.current.add(m.id));
  }, [historyQ.data]);

  const [text, setText] = useState('');
  const scrollerRef = useRef<HTMLDivElement | null>(null);
  const merged = [...(historyQ.data || []), ...liveMessages];

  useEffect(() => {
    scrollerRef.current?.scrollTo({ top: scrollerRef.current.scrollHeight });
  }, [merged.length]);

  if (roomQ.isLoading) return <div className="muted">Загружаем чат…</div>;
  if (roomQ.isError) {
    return (
      <div className="banner banner-info" style={{ marginTop: 16 }}>
        Чат станет доступен после того, как мастер примет заказ.
      </div>
    );
  }
  if (!roomQ.data) return null;

  const handleSend = async () => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setText('');
    const sent = status === 'open' && send({ text: trimmed });
    if (!sent) {
      try {
        const resp = await chatApi.send(roomQ.data!.id, trimmed);
        if (!seenIds.current.has(resp.data.id)) {
          seenIds.current.add(resp.data.id);
          setLiveMessages((prev) => [...prev, resp.data]);
        }
        qc.invalidateQueries({ queryKey: ['chat-messages', orderId] });
      } catch {
        setText(trimmed);
      }
    }
  };

  const statusLabel =
    status === 'open' ? 'на связи' :
    status === 'connecting' ? 'подключение…' :
    'не в сети';
  const statusClass =
    status === 'open' ? 'online' :
    status === 'connecting' ? 'connecting' :
    '';

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h3 style={{ margin: 0 }}>Чат</h3>
        <span className={`live-dot ${statusClass}`}>{statusLabel}</span>
      </div>
      <div ref={scrollerRef} className="chat-scroller">
        {merged.length === 0 && <div className="muted">Сообщений пока нет.</div>}
        {merged.map((m) => {
          const mine = me?.id === m.sender_id;
          return (
            <div key={m.id} className={`chat-msg ${mine ? 'mine' : ''}`}>
              <div className="chat-meta">
                {mine ? 'вы' : `участник №${m.sender_id}`} · {new Date(m.created_at).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })}
              </div>
              <div className="bubble">{m.text}</div>
            </div>
          );
        })}
      </div>
      <form
        className="row"
        style={{ marginTop: 12 }}
        onSubmit={(e) => {
          e.preventDefault();
          handleSend();
        }}
      >
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Сообщение…" />
        <button type="submit" disabled={!text.trim()}>Отправить</button>
      </form>
    </div>
  );
}
