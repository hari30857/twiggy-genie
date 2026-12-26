"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const { profile, cart, logout } = useAuth();

  const navLinks = [
    { href: "/", label: "Genie Chat" },
    { href: "/explore", label: "Explore" },
    { href: "/orders", label: "Orders" },
    { href: "/profile", label: "Profile" },
  ];

  const handleLogout = async () => {
    await logout();
    router.push("/");
  };

  return (
    <header className="sticky top-0 z-40 border-b border-orange-100 bg-white/95 backdrop-blur">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-2.5 shrink-0">
          <span className="h-9 w-9 rounded-xl bg-gradient-to-br from-orange-500 to-amber-500 text-white font-bold flex items-center justify-center shadow-sm">
            TG
          </span>
          <div className="leading-tight">
            <div className="font-bold text-stone-900 text-base">Twiggy Genie</div>
            <div className="text-[11px] text-stone-500 hidden sm:block">
              Safe AI Ordering • MCP
            </div>
          </div>
        </Link>

        {profile ? (
          <>
            <nav className="flex items-center gap-1 sm:gap-2 overflow-x-auto">
              {navLinks.map((item) => {
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`px-3 py-1.5 rounded-lg text-sm font-medium whitespace-nowrap transition ${
                      active
                        ? "bg-orange-50 text-orange-700"
                        : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>

            <div className="flex items-center gap-2.5 shrink-0">
              <div className="hidden md:flex items-center gap-1.5 text-xs bg-amber-50 border border-amber-200 text-amber-800 px-2.5 py-1 rounded-full">
                <span>{profile.city}</span>
                <span>•</span>
                <span className="capitalize font-semibold">{profile.diet}</span>
              </div>
              {cart && cart.total_items > 0 && (
                <Link
                  href="/"
                  className="text-xs font-semibold bg-orange-600 text-white px-2.5 py-1 rounded-full"
                >
                  {cart.total_items} in cart
                </Link>
              )}
              <button
                onClick={handleLogout}
                className="text-sm text-stone-600 hover:text-red-600 font-medium px-2 py-1"
              >
                Logout
              </button>
            </div>
          </>
        ) : (
          <div className="flex items-center gap-2">
            <Link
              href="/login"
              className="px-3.5 py-1.5 rounded-lg text-sm font-medium text-stone-700 hover:bg-stone-100"
            >
              Log in
            </Link>
            <Link
              href="/signup"
              className="px-4 py-1.5 rounded-lg text-sm font-semibold bg-orange-600 text-white hover:bg-orange-700 transition"
            >
              Sign up
            </Link>
          </div>
        )}
      </div>
    </header>
  );
}
