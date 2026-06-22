import { create } from 'zustand';
import { authApi } from '@/api/endpoints';
import { tokenStorage } from '@/api/client';
import type { User, UserRole } from '@/types';

interface AuthState {
  user: User | null;
  loading: boolean;
  /** True пока bootstrap ещё не завершён. Используется в Guards, чтобы не редиректить раньше времени. */
  initializing: boolean;
  error: string | null;
  bootstrap: () => Promise<void>;
  requestOtp: (phone: string) => Promise<string | null>;
  verifyOtp: (phone: string, code: string, role: UserRole) => Promise<User>;
  logout: () => Promise<void>;
}

export const useAuth = create<AuthState>((set) => ({
  user: null,
  loading: false,
  // если в localStorage есть access — мы в процессе инициализации (восстанавливаем сессию)
  initializing: !!localStorage.getItem('homeservice.access'),
  error: null,

  bootstrap: async () => {
    if (!tokenStorage.getAccess()) {
      set({ initializing: false });
      return;
    }
    try {
      const { data } = await authApi.me();
      set({ user: data, initializing: false });
    } catch {
      tokenStorage.clear();
      set({ user: null, initializing: false });
    }
  },

  requestOtp: async (phone) => {
    set({ loading: true, error: null });
    try {
      const { data } = await authApi.requestOtp(phone);
      set({ loading: false });
      return data.dev_code ?? null;
    } catch (e) {
      set({ loading: false, error: errMessage(e) });
      throw e;
    }
  },

  verifyOtp: async (phone, code, role) => {
    set({ loading: true, error: null });
    try {
      const { data } = await authApi.verifyOtp(phone, code, role);
      tokenStorage.set(data.access, data.refresh);
      set({ user: data.user, loading: false, initializing: false });
      return data.user;
    } catch (e) {
      set({ loading: false, error: errMessage(e) });
      throw e;
    }
  },

  logout: async () => {
    const refresh = tokenStorage.getRefresh();
    if (refresh) {
      try { await authApi.logout(refresh); } catch { /* ignore */ }
    }
    tokenStorage.clear();
    set({ user: null });
  },
}));

function errMessage(e: unknown): string {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const anyErr = e as any;
  return anyErr?.response?.data?.error?.message || anyErr?.message || 'Неизвестная ошибка';
}
