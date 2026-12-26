"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  ManualAddressForm,
  updateFormattedAddressCity,
} from "@/components/ManualAddressForm";
import {
  SUPPORTED_ALLERGENS,
  SUPPORTED_CITIES,
  type DietType,
  type StructuredAddress,
} from "@/lib/types";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const { refreshSession } = useAuth();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState<string>("Bengaluru");
  const [showAddress, setShowAddress] = useState(false);
  const [addressData, setAddressData] = useState<StructuredAddress>({
    address: null,
    address_street: null,
    address_locality: null,
    address_state: null,
    address_pincode: null,
    address_lat: null,
    address_lng: null,
    google_place_id: null,
    city: "Bengaluru",
  });
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [budget, setBudget] = useState(500);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleAllergen = (item: string) => {
    setAllergens((prev) =>
      prev.includes(item) ? prev.filter((a) => a !== item) : [...prev, item]
    );
  };

  const handleCityChange = (nextCity: string) => {
    const prevCity = city;
    setCity(nextCity);
    setAddressData((prev) => ({
      ...prev,
      city: nextCity,
      address: updateFormattedAddressCity(prev.address, prevCity, nextCity),
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);

    try {
      if (mode === "signup") {
        await api.signup({
          name: name.trim(),
          email: email.trim(),
          password,
          profile: {
            city,
            address: showAddress ? addressData.address : null,
            address_street: showAddress ? addressData.address_street : null,
            address_locality: showAddress ? addressData.address_locality : null,
            address_state: showAddress ? addressData.address_state : null,
            address_pincode: showAddress ? addressData.address_pincode : null,
            address_lat: null,
            address_lng: null,
            google_place_id: null,
            diet,
            allergens,
            budget: Number(budget),
          },
        });
      }
      await api.login(email.trim(), password);
      await refreshSession();
      router.push("/");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Something went wrong. Please retry."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto card-surface p-6 sm:p-8 mt-4">
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-stone-900">
          {mode === "login" ? "Welcome back" : "Create your Twiggy Genie account"}
        </h1>
        <p className="text-sm text-stone-600 mt-1">
          {mode === "login"
            ? "Log in to chat with Genie, browse menus, and track orders."
            : "Set your diet, allergen restrictions, and city so every order stays safe."}
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        {mode === "signup" && (
          <div>
            <label className="block text-sm font-medium text-stone-700 mb-1">
              Full name
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Aarav Sharma"
              className="w-full rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
            />
          </div>
        )}

        <div>
          <label className="block text-sm font-medium text-stone-700 mb-1">
            Email
          </label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="w-full rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-stone-700 mb-1">
            Password {mode === "signup" && "(min 8 characters)"}
          </label>
          <input
            type="password"
            required
            minLength={mode === "signup" ? 8 : 1}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="w-full rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        {mode === "signup" && (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-stone-100">
              <div>
                <label className="block text-sm font-medium text-stone-700 mb-1">
                  City
                </label>
                <select
                  value={city}
                  onChange={(e) => handleCityChange(e.target.value)}
                  className="w-full rounded-xl border border-stone-300 px-3 py-2.5 text-sm bg-white focus:border-orange-500 focus:outline-none"
                >
                  {SUPPORTED_CITIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-stone-700 mb-1">
                  Diet preference
                </label>
                <select
                  value={diet}
                  onChange={(e) => setDiet(e.target.value as DietType)}
                  className="w-full rounded-xl border border-stone-300 px-3 py-2.5 text-sm bg-white focus:border-orange-500 focus:outline-none"
                >
                  <option value="veg">Vegetarian (veg)</option>
                  <option value="jain">Jain</option>
                  <option value="eggetarian">Eggetarian</option>
                  <option value="nonveg">Non-Vegetarian</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-stone-700 mb-1">
                Default budget per order (₹)
              </label>
              <input
                type="number"
                min={50}
                max={100000}
                required
                value={budget}
                onChange={(e) => setBudget(Number(e.target.value))}
                className="w-full rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm focus:border-orange-500 focus:outline-none"
              />
            </div>

            <div className="space-y-3">
              <button
                type="button"
                onClick={() => setShowAddress((prev) => !prev)}
                className="w-full flex items-center justify-between rounded-xl border border-stone-200 bg-stone-50 px-3.5 py-2.5 text-left text-sm font-medium text-stone-700 hover:bg-stone-100 transition"
                aria-expanded={showAddress}
              >
                <span>Delivery address (optional)</span>
                <span className="text-xs text-orange-600 font-semibold">
                  {showAddress ? "Hide" : "Add address"}
                </span>
              </button>

              {showAddress && (
                <ManualAddressForm
                  initialName={name}
                  city={city}
                  value={addressData}
                  onChange={setAddressData}
                />
              )}
            </div>

            <div>
              <label className="block text-sm font-medium text-stone-700 mb-2">
                Allergens to block (strictly enforced by backend)
              </label>
              <div className="flex flex-wrap gap-2">
                {SUPPORTED_ALLERGENS.map((item) => {
                  const selected = allergens.includes(item);
                  return (
                    <button
                      key={item}
                      type="button"
                      onClick={() => toggleAllergen(item)}
                      className={`px-3 py-1.5 rounded-full text-xs font-medium border transition capitalize ${
                        selected
                          ? "bg-red-600 text-white border-red-600"
                          : "bg-white text-stone-700 border-stone-300 hover:border-red-300"
                      }`}
                    >
                      {item.replace("_", " ")}
                    </button>
                  );
                })}
              </div>
            </div>
          </>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-xl bg-orange-600 text-white font-semibold py-2.5 text-sm hover:bg-orange-700 disabled:opacity-60 transition"
        >
          {submitting
            ? "Please wait..."
            : mode === "login"
            ? "Log in"
            : "Create account"}
        </button>
      </form>

      <p className="text-center text-sm text-stone-600 mt-5">
        {mode === "login" ? (
          <>
            New to Twiggy Genie?{" "}
            <Link href="/signup" className="text-orange-600 font-semibold hover:underline">
              Create an account
            </Link>
          </>
        ) : (
          <>
            Already have an account?{" "}
            <Link href="/login" className="text-orange-600 font-semibold hover:underline">
              Log in
            </Link>
          </>
        )}
      </p>
    </div>
  );
}
