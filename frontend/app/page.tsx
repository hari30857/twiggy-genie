"use client";

import Link from "next/link";
import { ChatWorkspace } from "@/components/ChatWorkspace";
import { useAuth } from "@/lib/auth-context";

export default function HomePage() {
  const { profile, loading } = useAuth();

  if (loading) {
    return (
      <div className="py-20 text-center text-sm text-stone-500">
        Loading Twiggy Genie...
      </div>
    );
  }

  if (profile) {
    return <ChatWorkspace />;
  }

  return (
    <div className="py-10 sm:py-16 space-y-14">
      <section className="text-center max-w-3xl mx-auto space-y-6">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-orange-100 text-orange-800 text-xs font-semibold">
          India AI Open Hackathon • Round 2
        </div>
        <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-stone-900 leading-tight">
          Order Indian food safely with{" "}
          <span className="text-orange-600">Twiggy Genie</span>
        </h1>
        <p className="text-base sm:text-lg text-stone-600 leading-relaxed">
          An AI ordering agent powered by 8 authenticated MCP tools. Every
          dietary rule, allergen block, city check, and confirmation gate is
          enforced directly in backend code — never left to chance.
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <Link
            href="/signup"
            className="px-6 py-3 rounded-xl bg-orange-600 text-white font-semibold text-sm hover:bg-orange-700 shadow-sm transition"
          >
            Get Started Free
          </Link>
          <Link
            href="/login"
            className="px-6 py-3 rounded-xl border border-stone-300 bg-white text-stone-800 font-semibold text-sm hover:bg-stone-50 transition"
          >
            Log in
          </Link>
        </div>
      </section>

      <section className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="card-surface p-6 space-y-2">
          <div className="h-10 w-10 rounded-xl bg-emerald-100 text-emerald-700 font-bold flex items-center justify-center text-sm">
            SAFE
          </div>
          <h2 className="font-bold text-stone-900">Diet & Allergen Guards</h2>
          <p className="text-sm text-stone-600">
            Supports Veg, Jain, Eggetarian, and Non-Veg diets plus strict blocking
            of all 7 allergens across 3,000 real dishes.
          </p>
        </div>

        <div className="card-surface p-6 space-y-2">
          <div className="h-10 w-10 rounded-xl bg-orange-100 text-orange-700 font-bold flex items-center justify-center text-sm">
            MCP
          </div>
          <h2 className="font-bold text-stone-900">8 Authenticated Tools</h2>
          <p className="text-sm text-stone-600">
            Stateless Streamable HTTP server at <code>/mcp</code> with Bearer
            JWT isolation, live tool execution traces, and prompt-injection defense.
          </p>
        </div>

        <div className="card-surface p-6 space-y-2">
          <div className="h-10 w-10 rounded-xl bg-amber-100 text-amber-800 font-bold flex items-center justify-center text-sm">
            2FA
          </div>
          <h2 className="font-bold text-stone-900">Confirmation Gates</h2>
          <p className="text-sm text-stone-600">
            Single-use expiring <code>confirmation_id</code> bound to cart hash,
            plus separate second confirmation for orders above ₹2,000.
          </p>
        </div>
      </section>
    </div>
  );
}
