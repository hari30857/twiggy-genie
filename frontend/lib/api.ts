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

const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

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

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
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
      diet: DietType;
      allergens: string[];
      budget: number;
    };
  }) {
    return request<{ id: string; name: string; email: string }>(
      "/api/auth/signup",
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
  },

  login(email: string, password: string) {
    return request<{ token: string; token_type: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },

  getProfile(token: string) {
    return request<UserProfile>("/api/profile", { method: "GET" }, token);
  },

  updateProfile(
    token: string,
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
    return request<UserProfile>(
      "/api/profile",
      { method: "PUT", body: JSON.stringify(updates) },
      token
    );
  },

  searchRestaurants(
    token: string,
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
      `/api/restaurants${suffix}`,
      { method: "GET" },
      token
    );
  },

  getMenu(
    token: string,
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
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu${suffix}`,
      { method: "GET" },
      token
    );
  },

  getCart(token: string) {
    return request<CartResponse>("/api/cart", { method: "GET" }, token);
  },

  addToCart(token: string, dish_id: string, quantity = 1) {
    return request<Record<string, unknown>>(
      "/api/cart/items",
      {
        method: "POST",
        body: JSON.stringify({ dish_id, quantity }),
      },
      token
    );
  },

  updateCartItem(token: string, dish_id: string, quantity: number) {
    return request<CartResponse>(
      `/api/cart/items/${encodeURIComponent(dish_id)}`,
      {
        method: "PATCH",
        body: JSON.stringify({ quantity }),
      },
      token
    );
  },

  removeCartItem(token: string, dish_id: string) {
    return request<CartResponse>(
      `/api/cart/items/${encodeURIComponent(dish_id)}`,
      { method: "DELETE" },
      token
    );
  },

  clearCart(token: string) {
    return request<CartResponse>("/api/cart", { method: "DELETE" }, token);
  },

  previewOrder(token: string, delivery_address?: string) {
    return request<OrderPreview>(
      "/api/orders/preview",
      {
        method: "POST",
        body: JSON.stringify({ delivery_address: delivery_address || null }),
      },
      token
    );
  },

  placeOrder(
    token: string,
    confirmation_id: string,
    confirm_high_value = false
  ) {
    return request<Order & { success: boolean; message: string }>(
      "/api/orders",
      {
        method: "POST",
        body: JSON.stringify({ confirmation_id, confirm_high_value }),
      },
      token
    );
  },

  listOrders(token: string) {
    return request<{ count: number; orders: Order[] }>(
      "/api/orders",
      { method: "GET" },
      token
    );
  },

  getOrder(token: string, orderId: string) {
    return request<Order & { success: boolean }>(
      `/api/orders/${encodeURIComponent(orderId)}`,
      { method: "GET" },
      token
    );
  },

  cancelOrder(token: string, orderId: string, reason?: string) {
    return request<Order & { success: boolean; message: string }>(
      `/api/orders/${encodeURIComponent(orderId)}/cancel`,
      {
        method: "POST",
        body: JSON.stringify({ reason: reason || "Cancelled by user" }),
      },
      token
    );
  },

  sendChat(token: string, message: string, session_id?: string | null) {
    return request<ChatResponse>(
      "/api/chat",
      {
        method: "POST",
        body: JSON.stringify({ message, session_id: session_id || null }),
      },
      token
    );
  },

  getChatHistory(token: string, sessionId: string) {
    return request<{ session_id: string; messages: ChatHistoryMessage[] }>(
      `/api/chat/sessions/${encodeURIComponent(sessionId)}`,
      { method: "GET" },
      token
    );
  },
};
