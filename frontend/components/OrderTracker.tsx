"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { Order } from "@/lib/types";

export function OrderTracker() {
  const { isAuthenticated } = useAuth();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadOrders = useCallback(async () => {
    if (!isAuthenticated) return;
    try {
      const res = await api.listOrders();
      setOrders(res.orders);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to load orders."
      );
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    const fetchOnce = async () => {
      try {
        const res = await api.listOrders();
        if (active) {
          setOrders(res.orders);
          setError(null);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof ApiError ? err.message : "Failed to load orders."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    void fetchOnce();
    const timer = setInterval(() => void fetchOnce(), 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [isAuthenticated]);

  const handleCancel = async (orderId: string) => {
    if (!isAuthenticated) return;
    setError(null);
    setBusyId(orderId);
    try {
      await api.cancelOrder(orderId, "Cancelled by user in web app");
      await loadOrders();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not cancel order."
      );
    } finally {
      setBusyId(null);
    }
  };

  if (loading) {
    return (
      <div className="card-surface p-8 text-center text-sm text-stone-500">
        Loading your orders...
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-stone-900">Your Orders</h1>
          <p className="text-xs text-stone-500">
            Live deterministic status updates automatically every 15 seconds.
          </p>
        </div>
        <button
          onClick={loadOrders}
          className="px-3.5 py-1.5 rounded-lg border border-stone-300 text-xs font-medium hover:bg-stone-50"
        >
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {orders.length === 0 ? (
        <div className="card-surface p-10 text-center text-sm text-stone-500">
          You have not placed any orders yet.
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((order) => (
            <div key={order.order_id} className="card-surface p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="font-bold text-stone-900 text-base">
                    {order.restaurant.name}{" "}
                    <span className="text-xs font-normal text-stone-500">
                      • {order.restaurant.city}
                    </span>
                  </div>
                  <div className="text-xs text-stone-500 mt-0.5 font-mono">
                    ID: {order.order_id}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <span
                    className={`text-xs font-bold px-3 py-1 rounded-full ${
                      order.status === "CANCELLED"
                        ? "bg-red-100 text-red-700"
                        : order.status === "DELIVERED"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-orange-100 text-orange-800"
                    }`}
                  >
                    {order.status.replaceAll("_", " ")}
                  </span>
                  {order.can_cancel && (
                    <button
                      disabled={busyId === order.order_id}
                      onClick={() => handleCancel(order.order_id)}
                      className="text-xs font-semibold px-3 py-1 rounded-full border border-red-300 text-red-600 hover:bg-red-50 disabled:opacity-50"
                    >
                      {busyId === order.order_id ? "..." : "Cancel"}
                    </button>
                  )}
                </div>
              </div>

              {order.status !== "CANCELLED" && (
                <div className="grid grid-cols-5 gap-2">
                  {order.timeline.map((step) => (
                    <div key={step.stage} className="space-y-1">
                      <div
                        className={`h-2 rounded-full ${
                          step.completed ? "bg-orange-500" : "bg-stone-200"
                        }`}
                      />
                      <div
                        className={`text-[10px] font-medium text-center truncate ${
                          step.current
                            ? "text-orange-700 font-bold"
                            : step.completed
                            ? "text-stone-700"
                            : "text-stone-400"
                        }`}
                      >
                        {step.stage.replaceAll("_", " ")}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div className="border-t border-stone-100 pt-3 flex flex-wrap justify-between gap-3 text-xs text-stone-600">
                <div className="space-y-1">
                  {order.items.map((item) => (
                    <div key={item.dish_id}>
                      {item.quantity}× {item.dish_name} (₹{item.line_total})
                    </div>
                  ))}
                </div>
                <div className="text-right">
                  <div className="text-sm font-bold text-stone-900">
                    Total: ₹{order.total_amount}
                  </div>
                  {order.status !== "CANCELLED" && order.status !== "DELIVERED" && (
                    <div className="text-orange-700 font-medium">
                      ETA ~{order.remaining_eta_minutes} mins
                    </div>
                  )}
                  {order.cancel_reason && (
                    <div className="text-red-600 mt-0.5">
                      {order.cancel_reason}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
