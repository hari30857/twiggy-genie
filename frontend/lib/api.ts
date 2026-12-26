import type {
  CartResponse,
  ChatHistoryMessage,
  ChatResponse,
  DietType,
  MenuResponse,
  Order,
  OrderPreview,
  Restaurant,
  UserProfile,
} from "./types";

const API_BASE = "/api/proxy";
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
const CSRF_HEADER_NAME = "X-Requested-With";
const CSRF_HEADER_VALUE = "TwiggyGenie";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const record = payload as Record<string, unknown>;
  const detail = record.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    const nested = detail as Record<string, unknown>;
    if (typeof nested.error === "string") return nested.error;
    if (typeof nested.message === "string") return nested.message;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as Record<string, unknown>;
    if (typeof first.msg === "string") return first.msg;
  }
  if (typeof record.error === "string") return record.error;
  if (typeof record.message === "string") return record.message;
  return fallback;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };

  if (UNSAFE_METHODS.has(method)) {
    headers[CSRF_HEADER_NAME] = CSRF_HEADER_VALUE;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { message: text };
    }
  }

  if (!res.ok) {
    throw new ApiError(
      extractErrorMessage(data, `Request failed (${res.status})`),
      res.status,
      data
    );
  }
  return data as T;
}

export const api = {
  signup(payload: {
    name: string;
    email: string;
    password: string;
    profile: {
      city: string;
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
      budget: number;
    };
  }) {
    return request<{ id: string; name: string; email: string }>(
      "/auth/signup",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  login(email: string, password: string) {
    return request<{ authenticated: boolean; user_id: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },

  logout() {
    return request<{ authenticated: boolean; message: string }>(
      "/auth/logout",
      {
        method: "POST",
      }
    );
  },

  getProfile() {
    return request<UserProfile>("/profile", { method: "GET" });
  },

  updateProfile(
    updates: Partial<{
      city: string;
      address: string | null;
      address_street: string | null;
      address_locality: string | null;
      address_state: string | null;
      address_pincode: string | null;
      address_lat: number | null;
      address_lng: number | null;
      google_place_id: string | null;
      diet: DietType;
      allergens: string[];
      budget: number;
    }>
  ) {
    return request<UserProfile>("/profile", {
      method: "PUT",
      body: JSON.stringify(updates),
    });
  },

  searchRestaurants(
    params: {
      city?: string;
      query?: string;
      cuisine?: string;
      only_open?: boolean;
      min_rating?: number;
      max_price?: number;
      max_spice?: number;
      jain_only?: boolean;
      apply_profile_filters?: boolean;
      limit?: number;
    } = {}
  ) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ count: number; restaurants: Restaurant[] }>(
      `/restaurants${suffix}`,
      { method: "GET" }
    );
  },

  getMenu(
    restaurantId: string,
    params: {
      query?: string;
      max_price?: number;
      max_spice?: number;
      jain_only?: boolean;
      only_safe?: boolean;
    } = {}
  ) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<MenuResponse>(
      `/restaurants/${encodeURIComponent(restaurantId)}/menu${suffix}`,
      { method: "GET" }
    );
  },

  getCart() {
    return request<CartResponse>("/cart", { method: "GET" });
  },

  addToCart(dish_id: string, quantity = 1) {
    return request<Record<string, unknown>>("/cart/items", {
      method: "POST",
      body: JSON.stringify({ dish_id, quantity }),
    });
  },

  updateCartItem(dish_id: string, quantity: number) {
    return request<CartResponse>(`/cart/items/${encodeURIComponent(dish_id)}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    });
  },

  removeCartItem(dish_id: string) {
    return request<CartResponse>(`/cart/items/${encodeURIComponent(dish_id)}`, {
      method: "DELETE",
    });
  },

  clearCart() {
    return request<CartResponse>("/cart", { method: "DELETE" });
  },

  previewOrder(delivery_address?: string) {
    return request<OrderPreview>("/orders/preview", {
      method: "POST",
      body: JSON.stringify({ delivery_address: delivery_address || null }),
    });
  },

  placeOrder(confirmation_id: string, confirm_high_value = false) {
    return request<Order & { success: boolean; message: string }>("/orders", {
      method: "POST",
      body: JSON.stringify({ confirmation_id, confirm_high_value }),
    });
  },

  listOrders() {
    return request<{ count: number; orders: Order[] }>("/orders", {
      method: "GET",
    });
  },

  getOrder(orderId: string) {
    return request<Order & { success: boolean }>(
      `/orders/${encodeURIComponent(orderId)}`,
      { method: "GET" }
    );
  },

  cancelOrder(orderId: string, reason?: string) {
    return request<Order & { success: boolean; message: string }>(
      `/orders/${encodeURIComponent(orderId)}/cancel`,
      {
        method: "POST",
        body: JSON.stringify({ reason: reason || "Cancelled by user" }),
      }
    );
  },

  sendChat(message: string, session_id?: string | null) {
    return request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify({ message, session_id: session_id || null }),
    });
  },

  getChatHistory(sessionId: string) {
    return request<{ session_id: string; messages: ChatHistoryMessage[] }>(
      `/chat/sessions/${encodeURIComponent(sessionId)}`,
      { method: "GET" }
    );
  },
};
