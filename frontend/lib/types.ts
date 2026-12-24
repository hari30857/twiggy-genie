export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export const SUPPORTED_CITIES = [
  "Bengaluru",
  "Chennai",
  "Delhi",
  "Hyderabad",
  "Mumbai",
  "Pune",
] as const;

export const SUPPORTED_ALLERGENS = [
  "dairy",
  "egg",
  "gluten",
  "peanut",
  "shellfish",
  "soy",
  "tree_nut",
] as const;

export const CUISINES = [
  "Biryani",
  "Chinese",
  "Desserts",
  "Healthy",
  "North Indian",
  "Seafood",
  "South Indian",
  "Street Food",
] as const;

export interface StructuredAddress {
  address: string | null;
  address_street: string | null;
  address_locality: string | null;
  address_state: string | null;
  address_pincode: string | null;
  address_lat: number | null;
  address_lng: number | null;
  google_place_id: string | null;
  city?: string;
}

export interface UserProfile {
  user_id: string;
  name: string;
  email: string;
  address: string | null;
  address_street?: string | null;
  address_locality?: string | null;
  address_state?: string | null;
  address_pincode?: string | null;
  address_lat?: number | null;
  address_lng?: number | null;
  google_place_id?: string | null;
  diet: DietType;
  allergens: string[];
  city: string;
  budget: number;
}

export interface Dish {
  id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  eta_minutes: number;
  rating: number;
  is_safe_for_profile?: boolean;
  safety_warnings?: string[];
  conflicting_allergens?: string[];
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  rating: number;
  price_band: number;
  open_hours: string;
  is_open: boolean;
  lat?: number;
  lng?: number;
  estimated_eta_minutes: number | null;
  min_matching_price?: number | null;
  matching_dishes?: Dish[];
  untrusted_description?: string;
}

export interface MenuResponse {
  success: boolean;
  restaurant: Restaurant;
  total_dishes_returned: number;
  menu: Dish[];
}

export interface CartItem {
  dish_id: string;
  dish_name: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  quantity: number;
  unit_price: number;
  line_total: number;
  prep_minutes: number;
  is_safe: boolean;
  safety_issues: string[];
  conflicting_allergens: string[];
}

export interface CartResponse {
  success: boolean;
  cart_id: string | null;
  empty: boolean;
  restaurant: {
    id: string;
    name: string;
    city: string;
    cuisine: string;
    is_open: boolean;
  } | null;
  items: CartItem[];
  total_items: number;
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total_amount: number;
  high_value_threshold: number;
  requires_high_value_confirm: boolean;
  eta_minutes: number | null;
  can_checkout: boolean;
  validation_issues: string[];
}

export interface OrderPreview {
  success: boolean;
  confirmation_id: string;
  expires_at: string;
  restaurant: {
    id: string;
    name: string;
    city: string;
    cuisine: string;
  };
  delivery_address: string;
  items: {
    dish_id: string;
    dish_name: string;
    veg_type: string;
    quantity: number;
    unit_price: number;
    line_total: number;
  }[];
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total_amount: number;
  high_value_threshold: number;
  requires_high_value_confirm: boolean;
  eta_minutes: number;
  user_budget?: number;
  exceeds_user_budget?: boolean;
  message?: string;
  stage?: string;
}

export interface OrderTimelineStep {
  stage: string;
  completed: boolean;
  current: boolean;
}

export interface Order {
  order_id: string;
  restaurant: {
    id: string;
    name: string;
    city: string;
    cuisine: string;
  };
  status:
    | "PLACED"
    | "ACCEPTED"
    | "PREPARING"
    | "OUT_FOR_DELIVERY"
    | "DELIVERED"
    | "CANCELLED";
  can_cancel: boolean;
  delivery_address: string | null;
  subtotal: number;
  delivery_fee: number;
  taxes: number;
  total_amount: number;
  eta_minutes: number;
  remaining_eta_minutes: number;
  placed_at: string;
  updated_at: string;
  cancelled_at: string | null;
  cancel_reason: string | null;
  items: {
    dish_id: string;
    dish_name: string;
    veg_type: string;
    quantity: number;
    unit_price: number;
    line_total: number;
  }[];
  timeline: OrderTimelineStep[];
}

export interface ToolTrace {
  tool_name: string;
  arguments: Record<string, unknown>;
  status: "success" | "error" | "blocked";
  duration_ms: number;
  result_summary: string;
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  tool_traces: ToolTrace[];
  cart: CartResponse;
  pending_confirmation: OrderPreview | null;
  order_placed: boolean;
  model: string;
  usage: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
}

export interface ChatHistoryMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_traces: ToolTrace[];
  metadata?: {
    pending_confirmation?: OrderPreview | null;
    order_placed?: boolean;
  };
  created_at: string | null;
}
