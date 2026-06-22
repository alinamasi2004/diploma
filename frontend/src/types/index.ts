// API contract types — mirror backend serializers.

export type UserRole = 'customer' | 'master' | 'support';

export interface User {
  id: number;
  phone: string;
  role: UserRole;
  is_phone_verified: boolean;
  is_blocked: boolean;
  is_active: boolean;
  created_at: string;
}

export type OrderStatus =
  | 'created'
  | 'payment_pending'
  | 'published'
  | 'assigned'
  | 'paid'
  | 'in_progress'
  | 'work_marked_done'
  | 'confirmed'
  | 'dispute_opened'
  | 'emergency_flagged'
  | 'resolved_paid'
  | 'resolved_partial'
  | 'resolved_refund'
  | 'cancelled'
  | 'blocked';

export type PaymentStatus =
  | 'pending'
  | 'held'
  | 'captured'
  | 'refunded'
  | 'partially_refunded'
  | 'failed'
  | 'cancelled';

export type PayoutStatus = 'pending' | 'scheduled' | 'paid' | 'failed' | 'cancelled';

export type DisputeStatus = 'opened' | 'voting' | 'resolved' | 'cancelled';
export type DisputeResolution = 'pay_master' | 'partial_refund' | 'full_refund';

export type EmergencyStatus = 'open' | 'in_review' | 'resolved' | 'rejected';
export type EmergencyPriority = 'normal' | 'high' | 'critical';

export type SupportActionType =
  | 'full_refund'
  | 'partial_refund'
  | 'pay_master'
  | 'block_master'
  | 'block_customer'
  | 'unblock_user'
  | 'close_incident'
  | 'force_close_order';

export interface ServiceCategory {
  id: number;
  name: string;
  slug: string;
  description: string;
  icon: string;
  is_active: boolean;
  created_at: string;
}

export interface Profile {
  id: number;
  phone: string;
  role: UserRole;
  first_name: string;
  last_name: string;
  display_name: string;
  avatar: string | null;
  rating: string;
  reviews_count: number;
  created_at: string;
  updated_at: string;
}

export interface MasterProfile {
  id: number;
  phone: string;
  work_radius_km: number;
  base_address: string;
  latitude: number | null;
  longitude: number | null;
  categories: ServiceCategory[];
  is_verified: boolean;
  completed_orders_count: number;
  arbitration_score: number;
  is_available: boolean;
  bio: string;
  is_configured: boolean;
}

export interface Order {
  id: number;
  customer_id: number;
  master_id: number | null;
  category: ServiceCategory;
  title: string;
  description: string;
  address_full: string | null;
  address_public_area: string;
  latitude: number | null;
  longitude: number | null;
  price: string;
  status: OrderStatus;
  created_at: string;
  updated_at: string;
  assigned_at: string | null;
  paid_at: string | null;
  started_at: string | null;
  done_marked_at: string | null;
  can_confirm_after: string | null;
  completed_at: string | null;
  cancelled_at: string | null;
  emergency_flagged_at: string | null;
  dispute_opened_at: string | null;
  can_confirm_now: boolean;
  can_see_full_address?: boolean;
  is_address_approximate?: boolean;
  distance_km?: number | null;
}

export type OrderListItem = Pick<
  Order,
  | 'id'
  | 'customer_id'
  | 'master_id'
  | 'category'
  | 'title'
  | 'address_public_area'
  | 'latitude'
  | 'longitude'
  | 'price'
  | 'status'
  | 'created_at'
  | 'distance_km'
  | 'can_see_full_address'
  | 'is_address_approximate'
>;

export interface Payment {
  id: number;
  order_id: number;
  customer_id: number;
  amount: string;
  refunded_amount: string;
  provider: string;
  status: PaymentStatus;
  held_at: string | null;
  captured_at: string | null;
  refunded_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Payout {
  id: number;
  order_id: number;
  master_id: number;
  amount: string;
  status: PayoutStatus;
  scheduled_at: string | null;
  paid_at: string | null;
  created_at: string;
}

export interface DisputeJudge {
  id: number;
  master_id: number;
  vote: DisputeResolution | null;
  comment: string;
  assigned_at: string;
  voted_at: string | null;
}

export interface Dispute {
  id: number;
  order_id: number;
  opened_by_id: number;
  reason: string;
  comment: string;
  status: DisputeStatus;
  resolution: DisputeResolution | null;
  created_at: string;
  resolved_at: string | null;
  judges: DisputeJudge[];
}

export interface EmergencyIncident {
  id: number;
  order_id: number;
  created_by_id: number;
  customer_id: number;
  master_id: number | null;
  support_operator_id: number | null;
  reason: string;
  status: EmergencyStatus;
  priority: EmergencyPriority;
  created_at: string;
  handled_at: string | null;
}

export interface SupportActionLog {
  id: number;
  support_operator_id: number;
  order_id: number | null;
  incident_id: number | null;
  dispute_id: number | null;
  action_type: SupportActionType;
  comment: string;
  previous_status: string;
  new_status: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface Review {
  id: number;
  order_id: number;
  author_id: number;
  target_id: number;
  rating: number;
  comment: string;
  is_published: boolean;
  created_at: string;
  published_at: string | null;
}

export interface ChatRoom {
  id: number;
  order_id: number;
  customer_id: number;
  master_id: number;
  created_at: string;
}

export interface Message {
  id: number;
  room_id: number;
  sender_id: number;
  text: string;
  attachments: unknown[];
  is_read: boolean;
  created_at: string;
}

export interface Notification {
  id: number;
  type: string;
  title: string;
  body: string;
  payload: Record<string, unknown>;
  is_read: boolean;
  created_at: string;
}

export interface AuthTokens {
  access: string;
  refresh: string;
  user: User;
  is_new_user: boolean;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface APIError {
  error: {
    code: string;
    message: string;
  };
}
