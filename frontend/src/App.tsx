import { useEffect } from 'react';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppRoutes } from './router/AppRoutes';
import { useAuth } from './store/auth';
import { useNotificationsStream } from './hooks/useNotificationsStream';
import './styles/global.css';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function LiveSubscriptions() {
  // Subscribes to /ws/notifications/ for the logged-in user. Mounted once.
  useNotificationsStream();
  return null;
}

export function App() {
  const bootstrap = useAuth((s) => s.bootstrap);
  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <LiveSubscriptions />
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
