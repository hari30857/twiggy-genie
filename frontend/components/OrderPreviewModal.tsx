"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { OrderPreview } from "@/lib/types";

export function OrderPreviewModal({
  preview,
  onClose,
  onPlaced,
}: {
  preview: OrderPreview;
  onClose: () => void;
  onPlaced: (orderId: string) => void;
}) {
  const { isAuthenticated, profile, refreshCart } = useAuth();
  const hasExactCoords =
    profile?.address_lat != null && profile?.address_lng != null;
  const router = useRouter();
  const [step, setStep] = useState<"first" | "second">("first");
  const [placing, setPlacing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleConfirm = async () => {
    if (!isAuthenticated) return;
    setError(null);

    if (preview.requires_high_value_confirm && step === "first") {
      setStep("second");
      return;
    }

    setPlacing(true);
    try {
      const order = await api.placeOrder(
        preview.confirmation_id,
        preview.requires_high_value_confirm && step === "second"
      );
      await refreshCart();
      onPlaced(order.order_id);
      router.push("/orders");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to place order."
      );
    } finally {
      setPlacing(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl max-w-md w-full p-6 border border-orange-100">
        <div className="flex items-start justify-between gap-2 mb-4">
          <div>
            <h2 className="text-lg font-bold text-stone-900">
              {step === "second"
                ? "Second Confirmation Required"
                : "Confirm Your Order"}
            </h2>
            <p className="text-xs text-stone-500">
              {preview.restaurant.name} • {preview.restaurant.city} • ETA ~
              {preview.eta_minutes} mins{hasExactCoords ? "" : " (approx.)"}
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-stone-400 hover:text-stone-700 text-xl leading-none"
            aria-label="Close modal"
          >
            ×
          </button>
        </div>

        {preview.requires_high_value_confirm && (
          <div className="mb-4 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
            <strong>High-value safety check:</strong> This order totals{" "}
            <strong>₹{preview.total_amount}</strong> (above ₹
            {preview.high_value_threshold}). Two separate explicit confirmations
            are required before placing it.
          </div>
        )}

        <div className="space-y-2 border-y border-stone-100 py-3 max-h-48 overflow-y-auto">
          {preview.items.map((item) => (
            <div key={item.dish_id} className="flex justify-between text-sm">
              <span className="text-stone-700">
                {item.quantity}× {item.dish_name}
              </span>
              <span className="font-medium text-stone-900">
                ₹{item.line_total}
              </span>
            </div>
          ))}
        </div>

        <div className="space-y-1.5 text-sm py-3">
          <div className="flex justify-between text-stone-600">
            <span>Subtotal</span>
            <span>₹{preview.subtotal}</span>
          </div>
          <div className="flex justify-between text-stone-600">
            <span>Delivery fee</span>
            <span>₹{preview.delivery_fee}</span>
          </div>
          <div className="flex justify-between text-stone-600">
            <span>Taxes (5%)</span>
            <span>₹{preview.taxes}</span>
          </div>
          <div className="flex justify-between font-bold text-stone-900 text-base pt-2 border-t border-stone-100">
            <span>Total</span>
            <span>₹{preview.total_amount}</span>
          </div>
        </div>

        <div className="text-xs text-stone-500 mb-3">
          <div>
            Deliver to: <span className="text-stone-700">{preview.delivery_address}</span>
          </div>
          <div>
            Confirmation ref:{" "}
            <code className="bg-stone-100 px-1.5 py-0.5 rounded">
              {preview.confirmation_id.slice(0, 12)}…
            </code>
          </div>
        </div>

        {error && (
          <div className="mb-3 rounded-lg bg-red-50 border border-red-200 p-2.5 text-xs text-red-700">
            {error}
          </div>
        )}

        <div className="flex gap-2">
          <button
            onClick={onClose}
            disabled={placing}
            className="flex-1 rounded-xl border border-stone-300 py-2.5 text-sm font-medium text-stone-700 hover:bg-stone-50"
          >
            Cancel
          </button>
          <button
            onClick={handleConfirm}
            disabled={placing}
            className={`flex-1 rounded-xl py-2.5 text-sm font-semibold text-white transition disabled:opacity-60 ${
              step === "second"
                ? "bg-red-600 hover:bg-red-700"
                : "bg-orange-600 hover:bg-orange-700"
            }`}
          >
            {placing
              ? "Placing..."
              : step === "second"
              ? `Yes, Place ₹${preview.total_amount} Order`
              : preview.requires_high_value_confirm
              ? "Continue to 2nd Confirmation"
              : `Confirm ₹${preview.total_amount}`}
          </button>
        </div>
      </div>
    </div>
  );
}
