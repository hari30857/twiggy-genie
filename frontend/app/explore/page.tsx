"use client";

import Link from "next/link";
import { RestaurantExplorer } from "@/components/RestaurantExplorer";
import { useAuth } from "@/lib/auth-context";

export default function ExplorePage() {
  const { profile, loading } = useAuth();

  if (loading) {
    return (
      <div className="py-16 text-center text-sm text-stone-500">Loading...</div>
    );
  }

  if (!profile) {
    return (
      <div className="card-surface p-10 text-center space-y-3 max-w-md mx-auto mt-8">
        <h1 className="text-lg font-bold text-stone-900">Log in to explore</h1>
        <p className="text-sm text-stone-600">
          Menus and safety badges are personalized to your city, diet, and allergens.
        </p>
        <Link
          href="/login"
          className="inline-block px-5 py-2 rounded-xl bg-orange-600 text-white text-sm font-semibold"
        >
          Log in
        </Link>
      </div>
    );
  }

  return <RestaurantExplorer />;
}
