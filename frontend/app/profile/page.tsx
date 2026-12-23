"use client";

import { useState } from "react";
import Link from "next/link";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import {
  SUPPORTED_ALLERGENS,
  SUPPORTED_CITIES,
  type DietType,
  type UserProfile,
} from "@/lib/types";

function ProfileForm({
  token,
  profile,
  onSaved,
}: {
  token: string;
  profile: UserProfile;
  onSaved: () => Promise<void>;
}) {
  const [city, setCity] = useState(profile.city);
  const [address, setAddress] = useState(profile.address || "");
  const [diet, setDiet] = useState<DietType>(profile.diet);
  const [allergens, setAllergens] = useState<string[]>(profile.allergens || []);
  const [budget, setBudget] = useState(profile.budget);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const toggleAllergen = (item: string) => {
    setAllergens((prev) =>
      prev.includes(item) ? prev.filter((a) => a !== item) : [...prev, item]
    );
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    setSaving(true);
    try {
      await api.updateProfile(token, {
        city,
        address: address.trim() || null,
        diet,
        allergens,
        budget: Number(budget),
      });
      await onSaved();
      setMessage(
        "Preferences saved! Your cart and Genie guardrails are now revalidated."
      );
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Failed to save profile."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-xl mx-auto card-surface p-6 sm:p-8 space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-stone-900">
          Profile & Safety Preferences
        </h1>
        <p className="text-sm text-stone-500">
          {profile.name} • {profile.email}
        </p>
      </div>

      {message && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-stone-700 mb-1">
              City
            </label>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="w-full rounded-xl border border-stone-300 px-3 py-2.5 text-sm bg-white"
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
              Diet
            </label>
            <select
              value={diet}
              onChange={(e) => setDiet(e.target.value as DietType)}
              className="w-full rounded-xl border border-stone-300 px-3 py-2.5 text-sm bg-white"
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
            Default budget (₹)
          </label>
          <input
            type="number"
            min={50}
            max={100000}
            value={budget}
            onChange={(e) => setBudget(Number(e.target.value))}
            className="w-full rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-stone-700 mb-1">
            Delivery address
          </label>
          <input
            type="text"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="Street, Area, Landmark"
            className="w-full rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-stone-700 mb-2">
            Restricted allergens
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

        <button
          type="submit"
          disabled={saving}
          className="w-full rounded-xl bg-orange-600 text-white py-2.5 text-sm font-semibold hover:bg-orange-700 disabled:opacity-60 transition"
        >
          {saving ? "Saving..." : "Save Preferences"}
        </button>
      </form>
    </div>
  );
}

export default function ProfilePage() {
  const { token, profile, loading, refreshProfile, refreshCart } = useAuth();

  if (loading) {
    return (
      <div className="py-16 text-center text-sm text-stone-500">Loading...</div>
    );
  }

  if (!profile || !token) {
    return (
      <div className="card-surface p-10 text-center space-y-3 max-w-md mx-auto mt-8">
        <h1 className="text-lg font-bold text-stone-900">Log in to edit profile</h1>
        <Link
          href="/login"
          className="inline-block px-5 py-2 rounded-xl bg-orange-600 text-white text-sm font-semibold"
        >
          Log in
        </Link>
      </div>
    );
  }

  return (
    <ProfileForm
      key={profile.user_id + profile.diet + profile.city}
      token={token}
      profile={profile}
      onSaved={async () => {
        await Promise.all([refreshProfile(), refreshCart()]);
      }}
    />
  );
}
