import { api } from './client';
import type {
  AuthTokens, User, Profile, MasterProfile, ServiceCategory,
  Order, OrderListItem, Payment, Dispute, EmergencyIncident,
  SupportActionLog, Review, ChatRoom, Message, Notification,
  Paginated, UserRole, DisputeResolution, SupportActionType,
} from '@/types';

// ----- auth -----
export const authApi = {
  requestOtp: (phone: string) =>
    api.post<{ detail: string; dev_code?: string }>('/api/auth/request-otp/', { phone }),
  verifyOtp: (phone: string, code: string, role?: UserRole) =>
    api.post<AuthTokens>('/api/auth/verify-otp/', { phone, code, role }),
  me: () => api.get<User>('/api/auth/me/'),
  logout: (refresh: string) => api.post('/api/auth/logout/', { refresh }),
};

// ----- profile -----
export const profileApi = {
  me: () => api.get<Profile>('/api/profile/me/'),
  updateMe: (payload: Partial<Profile>) => api.patch<Profile>('/api/profile/me/', payload),
  master: () => api.get<MasterProfile>('/api/masters/me/'),
  updateMaster: (payload: {
    work_radius_km?: number;
    base_address?: string;
    base_lat?: number;
    base_lng?: number;
    categories_ids?: number[];
    bio?: string;
    is_available?: boolean;
  }) => api.patch<MasterProfile>('/api/masters/me/', payload),
};

// ----- categories -----
export const categoriesApi = {
  list: () => api.get<ServiceCategory[]>('/api/categories/'),
};

// ----- orders -----
export const ordersApi = {
  create: (payload: {
    category_id: number;
    title: string;
    description: string;
    address_full: string;
    address_public_area: string;
    latitude: number;
    longitude: number;
    price: string;
  }) => api.post<Order>('/api/orders/', payload),
  list: () => api.get<Paginated<OrderListItem>>('/api/orders/'),
  available: () => api.get<Paginated<OrderListItem>>('/api/orders/available/'),
  get: (id: number) => api.get<Order>(`/api/orders/${id}/`),
  pay: (id: number) => api.post<{ payment: Payment; order: Order }>(`/api/orders/${id}/pay/`),
  take: (id: number) => api.post<Order>(`/api/orders/${id}/take/`),
  start: (id: number) => api.post<Order>(`/api/orders/${id}/start/`),
  markDone: (id: number) => api.post<Order>(`/api/orders/${id}/mark-done/`),
  confirm: (id: number) => api.post<Order>(`/api/orders/${id}/confirm/`),
  cancel: (id: number, reason?: string) => api.post<Order>(`/api/orders/${id}/cancel/`, { reason }),
  openDispute: (id: number, reason: string, comment?: string) =>
    api.post<Dispute>(`/api/orders/${id}/open-dispute/`, { reason, comment }),
  emergency: (id: number, reason: string, priority: 'normal' | 'high' | 'critical' = 'high') =>
    api.post<EmergencyIncident>(`/api/orders/${id}/emergency/`, { reason, priority }),
};

// ----- payments -----
export const paymentsApi = {
  list: () => api.get<Paginated<Payment>>('/api/payments/'),
  get: (id: number) => api.get<Payment>(`/api/payments/${id}/`),
  mockConfirm: (id: number) => api.post<Payment>(`/api/payments/${id}/mock-confirm/`),
};

// ----- disputes -----
export const disputesApi = {
  list: () => api.get<Paginated<Dispute>>('/api/disputes/'),
  get: (id: number) => api.get<Dispute>(`/api/disputes/${id}/`),
  vote: (id: number, vote: DisputeResolution, comment?: string) =>
    api.post<Dispute>(`/api/disputes/${id}/vote/`, { vote, comment }),
};

// ----- support -----
export const supportApi = {
  incidents: () => api.get<Paginated<EmergencyIncident>>('/api/support/incidents/'),
  incident: (id: number) => api.get<EmergencyIncident>(`/api/support/incidents/${id}/`),
  takeIncident: (id: number) => api.post<EmergencyIncident>(`/api/support/incidents/${id}/take/`),
  resolveIncident: (id: number, action_type: SupportActionType, comment?: string, refund_split?: { customer_amount?: number; master_amount?: number; user_id?: number }) =>
    api.post<EmergencyIncident>(`/api/support/incidents/${id}/resolve/`, { action_type, comment, refund_split }),
  actionLog: () => api.get<SupportActionLog[]>('/api/support/action-log/'),
  blockUser: (user_id: number, comment?: string) =>
    api.post<SupportActionLog>('/api/support/block-user/', { user_id, comment }),
  resolveDispute: (id: number, resolution: 'pay_master' | 'partial_refund' | 'full_refund', comment?: string) =>
    api.post(`/api/support/disputes/${id}/resolve/`, { resolution, comment }),
};

// ----- reviews -----
export const reviewsApi = {
  forOrder: (orderId: number) => api.get<Review[]>(`/api/orders/${orderId}/reviews/`),
  submit: (orderId: number, rating: number, comment?: string) =>
    api.post<Review>(`/api/orders/${orderId}/reviews/`, { rating, comment }),
  forUser: (userId: number) => api.get<Review[]>(`/api/users/${userId}/reviews/`),
};

// ----- chat -----
export const chatApi = {
  forOrder: (orderId: number) => api.get<ChatRoom>(`/api/orders/${orderId}/chat/`),
  messages: (roomId: number) => api.get<Message[]>(`/api/chat/rooms/${roomId}/messages/`),
  send: (roomId: number, text: string) =>
    api.post<Message>(`/api/chat/rooms/${roomId}/messages/`, { text }),
};

// ----- notifications -----
export const notificationsApi = {
  list: () => api.get<Paginated<Notification>>('/api/notifications/'),
  read: (id: number) => api.post<Notification>(`/api/notifications/${id}/read/`),
  markAllRead: () => api.post('/api/notifications/mark-all-read/'),
};
