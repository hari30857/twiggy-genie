"use client";

import { useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { OrderPreview } from "@/lib/types";
import { OrderPreviewModal } from "./OrderPreviewModal";

export function CartPanel() {
  const { token, cart, setCart, profile, refreshProfile } = useAuth();
  const [busyDish, setBusyDish] = useState<string | null>(null);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [needsAddress, setNeedsAddress] = useState(false);
  const [addressInput, setAddressInput] = useState("");
  const [savingAddress, setSavingAddress] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleQty = async (dishId: string, nextQty: number) => {
    if (!token) return;
    setError(null);
    setBusyDish(dishId);
    try {
      const updated = await api.updateCartItem(token, dishId, nextQty);
      setCart(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update cart.");
    } finally {
      setBusyDish(null);
    }
  };

  const handleClear = async () => {
    if (!token) return;
    setError(null);
    try {
      const updated = await api.clearCart(token);
      setCart(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not clear cart.");
    }
  };

  const handlePreview = async () => {
    if (!token) return;
    setError(null);
    const savedAddress = (profile?.address || "").trim();
    if (!savedAddress) {
      setNeedsAddress(true);
      setError("Please enter your complete delivery address to continue.");
      return;
    }
    setPreviewLoading(true);
    try {
      const res = await api.previewOrder(token, savedAddress);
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

  const handleSaveAddressAndPreview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    const cleaned = addressInput.trim();
    if (!cleaned) {
      setError("Please enter a valid, complete delivery address.");
      return;
    }
    setError(null);
    setSavingAddress(true);
    try {
      const updatedProfile = await api.updateProfile(token, { address: cleaned });
      await refreshProfile();
      setNeedsAddress(false);
      setAddressInput("");
      const res = await api.previewOrder(token, updatedProfile.address || cleaned);
      setPreview(res);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not save delivery address."
      );
    } finally {
      setSavingAddress(false);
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
                {cart.eta_minutes ? ` • ETA ~${cart.eta_minutes}m` : ""}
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

          {needsAddress && (
            <form
              onSubmit={handleSaveAddressAndPreview}
              className="rounded-lg border border-amber-200 bg-amber-50 p-3 space-y-2"
            >
              <label className="block text-xs font-semibold text-amber-950">
                Complete Delivery Address
              </label>
              <textarea
                value={addressInput}
                onChange={(e) => setAddressInput(e.target.value)}
                rows={2}
                placeholder="Flat/House No., Street, Area, Landmark, Pincode"
                className="w-full rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-xs text-stone-900 focus:border-orange-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={savingAddress || !addressInput.trim()}
                className="w-full rounded-lg bg-amber-600 text-white py-1.5 text-xs font-semibold hover:bg-amber-700 disabled:opacity-50 transition"
              >
                {savingAddress
                  ? "Saving Address..."
                  : "Save Address & Review Order"}
              </button>
            </form>
          )}

          <button
            disabled={!cart.can_checkout || previewLoading || savingAddress}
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
