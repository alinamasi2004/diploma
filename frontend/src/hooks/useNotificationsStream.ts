import { useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useWebSocket } from './useWebSocket';
import { useAuth } from '@/store/auth';
import type { Notification } from '@/types';

/**
 * Subscribes to /ws/notifications/ and invalidates / updates the
 * ['notifications'] cache so all open pages refresh live.
 * Designed to be mounted once at the app level.
 */
export function useNotificationsStream() {
  const user = useAuth((s) => s.user);
  const qc = useQueryClient();

  const { status } = useWebSocket(user ? '/ws/notifications/' : null, {
    enabled: !!user,
    onMessage: (data) => {
      const n = data as Notification;
      // Update list cache shape: { count, next, previous, results: Notification[] }
      qc.setQueryData<{ count: number; next: string | null; previous: string | null; results: Notification[] } | undefined>(
        ['notifications'],
        (prev) => {
          if (!prev) return prev;
          if (prev.results.some((x) => x.id === n.id)) return prev;
          return { ...prev, count: prev.count + 1, results: [n, ...prev.results] };
        },
      );
      // Lightweight beep / title indicator
      if (typeof document !== 'undefined') {
        const baseTitle = document.title.replace(/^\(\d+\)\s/, '');
        const matches = baseTitle.match(/^\((\d+)\)/);
        const n0 = matches ? parseInt(matches[1], 10) : 0;
        document.title = `(${n0 + 1}) ${baseTitle}`;
      }
    },
  });

  useEffect(() => {
    // reset the title counter when the user navigates to /notifications
    const handler = () => {
      document.title = document.title.replace(/^\(\d+\)\s/, '');
    };
    window.addEventListener('focus', handler);
    return () => window.removeEventListener('focus', handler);
  }, []);

  return status;
}
