import type { Metadata } from "next";
import { Navbar } from "@/components/Navbar";
import { AuthProvider } from "@/lib/auth-context";
import "./globals.css";

export const metadata: Metadata = {
  title: "Twiggy Genie — Safe AI Food Ordering",
  description:
    "AI-powered Indian food ordering platform with strict diet, allergen, and confirmation guardrails over MCP.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col bg-[#fffaf5] text-stone-900 font-sans">
        <AuthProvider>
          <Navbar />
          <main className="flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 py-6">
            {children}
          </main>
        </AuthProvider>
      </body>
    </html>
  );
}
