"use client";

import Link from "next/link";
import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { OrderPreview } from "@/lib/types";
import { isStructuredAddressComplete } from "./ManualAddressForm";
import { OrderPreviewModal } from "./OrderPreviewModal";

export function CartPanel() {
  const { isAuthenticated, cart, setCart, profile } = useAuth();
  const [busyDish, setBusyDish] = useState<string | null>(null);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [needsAddress, setNeedsAddress] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const hasExactCoords =
    profile?.address_lat != null && profile?.address_lng != null;

  const addressCheck = profile
    ? isStructuredAddressComplete({
        address: profile.address,
        address_street: profile.address_street ?? null,
        address_locality: profile.address_locality ?? null,
        address_state: profile.address_state ?? null,
        address_pincode: profile.address_pincode ?? null,
        city: profile.city,
      })
    : { valid: false, missing: ["saved delivery address"] };

  const handleQty = async (dishId: string, nextQty: number) => {
    if (!isAuthenticated) return;
    setError(null);
    setBusyDish(dishId);
    try {
      const updated = await api.updateCartItem(dishId, nextQty);
      setCart(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update cart.");
    } finally {
      setBusyDish(null);
    }
  };

  const handleClear = async () => {
    if (!isAuthenticated) return;
    setError(null);
    try {
      const updated = await api.clearCart();
      setCart(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not clear cart.");
    }
  };

  const handlePreview = async () => {
    if (!isAuthenticated) return;
    setError(null);
    if (!addressCheck.valid) {
      setNeedsAddress(true);
      setError(
        `A complete delivery address is required before ordering (missing: ${addressCheck.missing.join(", ")}).`
      );
      return;
    }
    setPreviewLoading(true);
    try {
      const res = await api.previewOrder(profile?.address || undefined);
      setNeedsAddress(false);
      setPreview(res);
    } catch (err) {
      if (err instanceof ApiError) {
        const detail = err.detail as { detail?: { requires_delivery_address?: boolean } } | null;
        if (detail?.detail?.requires_delivery_address) {
          setNeedsAddress(true);
        }
        setError(err.message);
      } else {
        setError("Could not preview order.");
      }
    } finally {
      setPreviewLoading(false);
    }
  };

  return (
    <div className="card-surface p-4 flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h2 className="font-bold text-stone-900 text-base">Active Cart</h2>
        {cart && !cart.empty && (
          <button
            onClick={handleClear}
            className="text-xs text-red-600 hover:underline font-medium"
          >
            Clear
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          {error}
        </div>
      )}

      {!cart || cart.empty ? (
        <div className="text-sm text-stone-500 py-6 text-center border border-dashed border-stone-200 rounded-xl">
          Your cart is empty. Ask Genie or explore menus to add dishes.
        </div>
      ) : (
        <>
          {cart.restaurant && (
            <div className="text-xs bg-orange-50 border border-orange-100 rounded-lg px-3 py-2">
              <div className="font-semibold text-stone-900">
                {cart.restaurant.name}
              </div>
              <div className="text-stone-600">
                {cart.restaurant.city} • {cart.restaurant.cuisine}
                {cart.eta_minutes
                  ? ` • ETA ~${cart.eta_minutes}m${hasExactCoords ? "" : " (approx.)"}`
                  : ""}
              </div>
            </div>
          )}

          {cart.validation_issues.length > 0 && (
            <div className="rounded-lg bg-red-50 border border-red-200 p-2.5 text-xs text-red-700 space-y-1">
              {cart.validation_issues.map((issue, idx) => (
                <div key={idx}>• {issue}</div>
              ))}
            </div>
          )}

          <div className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
            {cart.items.map((item) => (
              <div
                key={item.dish_id}
                className="flex items-start justify-between gap-2 pb-2.5 border-b border-stone-100 last:border-b-0"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`inline-block h-2.5 w-2.5 rounded-sm shrink-0 ${
                        item.veg_type === "veg"
                          ? "bg-emerald-600"
                          : item.veg_type === "egg"
                          ? "bg-amber-500"
                          : "bg-red-600"
                      }`}
                      title={item.veg_type}
                    />
                    <span className="text-sm font-medium text-stone-900 truncate">
                      {item.dish_name}
                    </span>
                  </div>
                  <div className="text-[11px] text-stone-500 mt-0.5">
                    ₹{item.unit_price} each
                    {item.jain_friendly ? " • Jain" : ""}
                    {item.allergens.length > 0
                      ? ` • ${item.allergens.join(", ")}`
                      : ""}
                  </div>
                </div>

                <div className="flex items-center gap-1.5 shrink-0">
                  <button
                    disabled={busyDish === item.dish_id}
                    onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                    className="h-6 w-6 rounded border border-stone-300 text-xs font-bold hover:bg-stone-100 disabled:opacity-50"
                  >
                    −
                  </button>
                  <span className="text-xs font-semibold w-5 text-center">
                    {item.quantity}
                  </span>
                  <button
                    disabled={busyDish === item.dish_id}
                    onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                    className="h-6 w-6 rounded border border-stone-300 text-xs font-bold hover:bg-stone-100 disabled:opacity-50"
                  >
                    +
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="text-xs space-y-1 pt-2 border-t border-stone-100">
            <div className="flex justify-between text-stone-600">
              <span>Subtotal</span>
              <span>₹{cart.subtotal}</span>
            </div>
            <div className="flex justify-between text-stone-600">
              <span>Delivery</span>
              <span>₹{cart.delivery_fee}</span>
            </div>
            <div className="flex justify-between text-stone-600">
              <span>Taxes (5%)</span>
              <span>₹{cart.taxes}</span>
            </div>
            <div className="flex justify-between font-bold text-sm text-stone-900 pt-1">
              <span>Total</span>
              <span>₹{cart.total_amount}</span>
            </div>
          </div>

          {cart.requires_high_value_confirm && (
            <div className="text-[11px] bg-amber-50 border border-amber-200 text-amber-800 rounded-lg px-2.5 py-1.5">
              Orders above ₹{cart.high_value_threshold} require two explicit
              confirmations.
            </div>
          )}

          {(needsAddress || !addressCheck.valid) && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 space-y-2">
              <div className="text-xs font-semibold text-amber-950">
                Complete Delivery Address Required
              </div>
              <p className="text-[11px] text-amber-900">
                Please enter your complete delivery address in your Profile
                {addressCheck.missing.length > 0
                  ? ` (missing: ${addressCheck.missing.join(", ")})`
                  : ""}{" "}
                before previewing or placing an order.
              </p>
              <Link
                href="/profile"
                className="block w-full text-center rounded-lg bg-amber-600 text-white py-1.5 text-xs font-semibold hover:bg-amber-700 transition"
              >
                Update Delivery Address in Profile
              </Link>
            </div>
          )}

          <button
            disabled={!cart.can_checkout || previewLoading}
            onClick={handlePreview}
            className="w-full rounded-xl bg-orange-600 text-white py-2.5 text-sm font-semibold hover:bg-orange-700 disabled:opacity-50 transition"
          >
            {previewLoading ? "Validating..." : "Preview & Confirm Order"}
          </button>
        </>
      )}

      {preview && (
        <OrderPreviewModal
          preview={preview}
          onClose={() => setPreview(null)}
          onPlaced={() => setPreview(null)}
        />
      )}
    </div>
  );
}
