"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { CUISINES, type Dish, type Restaurant } from "@/lib/types";
import { CartPanel } from "./CartPanel";

export function RestaurantExplorer() {
  const { isAuthenticated, profile, refreshCart } = useAuth();
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [selected, setSelected] = useState<Restaurant | null>(null);
  const [menu, setMenu] = useState<Dish[]>([]);
  const [query, setQuery] = useState("");
  const [cuisine, setCuisine] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [onlyOpen, setOnlyOpen] = useState(true);
  const [loading, setLoading] = useState(false);
  const [menuLoading, setMenuLoading] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const profileCity = profile?.city;
  const hasExactCoords =
    profile?.address_lat != null && profile?.address_lng != null;

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    const run = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await api.searchRestaurants({
          city: profileCity,
          query: query.trim() || undefined,
          cuisine: cuisine || undefined,
          only_open: onlyOpen,
          max_price: maxPrice ? Number(maxPrice) : undefined,
          limit: 30,
        });
        if (active) setRestaurants(res.restaurants);
      } catch (err) {
        if (active) {
          setError(
            err instanceof ApiError
              ? err.message
              : "Failed to load restaurants."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    void run();
    return () => {
      active = false;
    };
  }, [isAuthenticated, profileCity, query, cuisine, onlyOpen, maxPrice]);

  const openMenu = async (rest: Restaurant) => {
    if (!isAuthenticated) return;
    setSelected(rest);
    setMenuLoading(true);
    setFeedback(null);
    setError(null);
    try {
      const res = await api.getMenu(rest.id);
      setMenu(res.menu);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load menu.");
    } finally {
      setMenuLoading(false);
    }
  };

  const handleAdd = async (dish: Dish) => {
    if (!isAuthenticated) return;
    setFeedback(null);
    setError(null);
    try {
      await api.addToCart(dish.id, 1);
      await refreshCart();
      setFeedback(`Added ${dish.name} to cart.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add dish.");
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      <div className="lg:col-span-8 space-y-4">
        <div className="card-surface p-4">
          <div className="flex flex-wrap items-center gap-3">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search restaurant or dish..."
              className="flex-1 min-w-[180px] rounded-xl border border-stone-300 px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none"
            />
            <select
              value={cuisine}
              onChange={(e) => setCuisine(e.target.value)}
              className="rounded-xl border border-stone-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">All cuisines</option>
              {CUISINES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <input
              type="number"
              min={50}
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              placeholder="Max ₹"
              className="w-24 rounded-xl border border-stone-300 px-3 py-2 text-sm"
            />
            <label className="flex items-center gap-1.5 text-xs text-stone-700 cursor-pointer">
              <input
                type="checkbox"
                checked={onlyOpen}
                onChange={(e) => setOnlyOpen(e.target.checked)}
              />
              Open only
            </label>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {error}
          </div>
        )}
        {feedback && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
            {feedback}
          </div>
        )}

        {selected ? (
          <div className="card-surface p-5 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <button
                  onClick={() => setSelected(null)}
                  className="text-xs text-orange-600 font-semibold hover:underline mb-1"
                >
                  ← Back to restaurants
                </button>
                <h2 className="text-xl font-bold text-stone-900">
                  {selected.name}
                </h2>
                <p className="text-xs text-stone-500">
                  {selected.cuisine} • {selected.city} • ★ {selected.rating} •{" "}
                  {selected.open_hours} •{" "}
                  <span
                    className={
                      selected.is_open ? "text-emerald-700 font-medium" : "text-red-600 font-medium"
                    }
                  >
                    {selected.is_open ? "Open" : "Closed"}
                  </span>
                </p>
              </div>
              <span className="text-xs font-mono bg-stone-100 px-2 py-1 rounded">
                {selected.id}
              </span>
            </div>

            {menuLoading ? (
              <div className="text-sm text-stone-500 py-8 text-center">
                Loading menu...
              </div>
            ) : (
              <div className="divide-y divide-stone-100">
                {menu.map((dish) => (
                  <div
                    key={dish.id}
                    className="py-3 flex items-center justify-between gap-3"
                  >
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <span
                          className={`h-2.5 w-2.5 rounded-sm ${
                            dish.veg_type === "veg"
                              ? "bg-emerald-600"
                              : dish.veg_type === "egg"
                              ? "bg-amber-500"
                              : "bg-red-600"
                          }`}
                        />
                        <span className="font-medium text-sm text-stone-900">
                          {dish.name}
                        </span>
                        <span className="text-[10px] font-mono text-stone-400">
                          {dish.id}
                        </span>
                        {dish.jain_friendly && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 font-medium">
                            Jain
                          </span>
                        )}
                        {dish.is_safe_for_profile === false && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-red-100 text-red-700 font-medium">
                            Restricted
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-stone-500 mt-1">
                        ₹{dish.price} • Spice {dish.spice_level}/5 • ~
                        {dish.eta_minutes}m ETA • ★ {dish.rating}
                        {dish.allergens.length > 0
                          ? ` • Allergens: ${dish.allergens.join(", ")}`
                          : " • No listed allergens"}
                      </div>
                    </div>
                    <button
                      disabled={
                        !selected.is_open || dish.is_safe_for_profile === false
                      }
                      onClick={() => handleAdd(dish)}
                      className="shrink-0 px-3.5 py-1.5 rounded-lg bg-orange-600 text-white text-xs font-semibold hover:bg-orange-700 disabled:bg-stone-200 disabled:text-stone-500 disabled:cursor-not-allowed transition"
                    >
                      {!selected.is_open
                        ? "Closed"
                        : dish.is_safe_for_profile === false
                        ? "Blocked"
                        : "Add"}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : loading ? (
          <div className="card-surface p-8 text-center text-sm text-stone-500">
            Searching restaurants in {profile?.city}...
          </div>
        ) : restaurants.length === 0 ? (
          <div className="card-surface p-8 text-center text-sm text-stone-500">
            No matching restaurants found with your filters and safety profile.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {restaurants.map((rest) => (
              <button
                key={rest.id}
                onClick={() => openMenu(rest)}
                className="card-surface p-4 text-left hover:border-orange-300 transition flex flex-col gap-2"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-bold text-stone-900">{rest.name}</div>
                    <div className="text-xs text-stone-500">
                      {rest.cuisine} • {rest.city}
                    </div>
                  </div>
                  <span className="text-xs font-semibold bg-emerald-50 text-emerald-700 px-2 py-0.5 rounded-lg">
                    ★ {rest.rating}
                  </span>
                </div>
                <div className="flex items-center justify-between text-xs text-stone-600 pt-1">
                  <span>
                    {rest.is_open ? "Open" : "Closed"} •{" "}
                    {rest.estimated_eta_minutes
                      ? `~${rest.estimated_eta_minutes}m${hasExactCoords ? "" : " (approx.)"}`
                      : rest.open_hours}
                  </span>
                  <span className="text-orange-600 font-semibold">
                    View menu →
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      <aside className="lg:col-span-4">
        <CartPanel />
      </aside>
    </div>
  );
}
