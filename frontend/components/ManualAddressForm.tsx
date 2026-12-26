"use client";

import { useState } from "react";
import type { StructuredAddress } from "@/lib/types";

const INDIAN_PINCODE_RE = /^[1-9]\d{5}$/;

export function isStructuredAddressComplete(
  addr: Pick<
    StructuredAddress,
    | "address"
    | "address_street"
    | "address_locality"
    | "address_state"
    | "address_pincode"
    | "city"
  >
): { valid: boolean; missing: string[] } {
  const missing: string[] = [];
  if (!addr.address?.trim()) missing.push("formatted address");
  if (!addr.address_street?.trim()) missing.push("house/flat number and street");
  if (!addr.address_locality?.trim()) missing.push("area/locality");
  if (!addr.city?.trim()) missing.push("city");
  if (!addr.address_state?.trim()) missing.push("state");
  if (
    !addr.address_pincode ||
    !INDIAN_PINCODE_RE.test(addr.address_pincode.trim())
  ) {
    missing.push("valid 6-digit PIN code (starting with 1-9)");
  }
  return { valid: missing.length === 0, missing };
}

function splitHouseAndStreet(street: string | null | undefined): {
  houseNo: string;
  streetName: string;
} {
  const raw = (street || "").trim();
  if (!raw) return { houseNo: "", streetName: "" };
  const idx = raw.indexOf(",");
  if (idx === -1) return { houseNo: raw, streetName: "" };
  return {
    houseNo: raw.slice(0, idx).trim(),
    streetName: raw.slice(idx + 1).trim(),
  };
}

function normalizeLandmark(raw: string): string {
  return raw.trim().replace(/^near\s+/i, "").trim();
}

export function extractLandmarkFromAddress(
  formatted: string | null | undefined
): string {
  if (!formatted) return "";
  const match = formatted.match(/(?:^|,\s*)Near\s+([^,]+)(?=\s*,|$)/i);
  return match ? match[1].trim() : "";
}

export function updateFormattedAddressCity(
  formatted: string | null | undefined,
  oldCity: string,
  newCity: string
): string | null {
  const nextCity = newCity.trim();
  const prevCity = oldCity.trim().toLowerCase();
  if (!formatted || !formatted.trim()) return null;
  if (!nextCity) return formatted.trim();

  const segments = formatted
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

  for (let i = segments.length - 1; i >= 0; i--) {
    if (prevCity && segments[i].toLowerCase() === prevCity) {
      segments[i] = nextCity;
      return segments.join(", ");
    }
  }

  return segments.join(", ");
}

function buildFormattedAddress(parts: {
  customerName: string;
  houseNo: string;
  streetName: string;
  locality: string;
  landmark: string;
  city: string;
  state: string;
  pincode: string;
}): string | null {
  const cleanLandmark = normalizeLandmark(parts.landmark);
  const segments = [
    parts.customerName.trim(),
    parts.houseNo.trim(),
    parts.streetName.trim(),
    parts.locality.trim(),
    cleanLandmark ? `Near ${cleanLandmark}` : "",
    parts.city.trim(),
  ].filter(Boolean);

  const state = parts.state.trim();
  const pincode = parts.pincode.trim();
  let tail = "";
  if (state && pincode) tail = `${state} - ${pincode}`;
  else if (state) tail = state;
  else if (pincode) tail = pincode;

  if (segments.length === 0 && !tail) return null;
  const full = [...segments, tail, "India"].filter(Boolean).join(", ");
  return full || null;
}

export function ManualAddressForm({
  initialName,
  city,
  value,
  onChange,
}: {
  initialName: string;
  city: string;
  value: StructuredAddress;
  onChange: (next: StructuredAddress) => void;
}) {
  const parsed = splitHouseAndStreet(value.address_street);

  const [customerName, setCustomerName] = useState(initialName || "");
  const [houseNo, setHouseNo] = useState(parsed.houseNo);
  const [streetName, setStreetName] = useState(parsed.streetName);
  const [locality, setLocality] = useState(value.address_locality || "");
  const [landmark, setLandmark] = useState(() =>
    extractLandmarkFromAddress(value.address)
  );
  const [stateName, setStateName] = useState(value.address_state || "");
  const [pincode, setPincode] = useState(value.address_pincode || "");

  const emitChange = (overrides: {
    customerName?: string;
    houseNo?: string;
    streetName?: string;
    locality?: string;
    landmark?: string;
    city?: string;
    stateName?: string;
    pincode?: string;
  }) => {
    const nextName = overrides.customerName ?? customerName;
    const nextHouse = overrides.houseNo ?? houseNo;
    const nextStreet = overrides.streetName ?? streetName;
    const nextLocality = overrides.locality ?? locality;
    const nextLandmark = overrides.landmark ?? landmark;
    const nextCity = overrides.city ?? city;
    const nextState = overrides.stateName ?? stateName;
    const nextPin = overrides.pincode ?? pincode;

    const combinedStreet = [nextHouse.trim(), nextStreet.trim()]
      .filter(Boolean)
      .join(", ");

    const formatted = buildFormattedAddress({
      customerName: nextName,
      houseNo: nextHouse,
      streetName: nextStreet,
      locality: nextLocality,
      landmark: nextLandmark,
      city: nextCity,
      state: nextState,
      pincode: nextPin,
    });

    onChange({
      address: formatted,
      address_street: combinedStreet || null,
      address_locality: nextLocality.trim() || null,
      address_state: nextState.trim() || null,
      address_pincode: nextPin.trim() || null,
      // Manual addresses never fabricate coordinates or Google Place IDs
      address_lat: null,
      address_lng: null,
      google_place_id: null,
      city: nextCity.trim() || undefined,
    });
  };

  const handleClear = () => {
    setHouseNo("");
    setStreetName("");
    setLocality("");
    setLandmark("");
    setStateName("");
    setPincode("");
    onChange({
      address: null,
      address_street: null,
      address_locality: null,
      address_state: null,
      address_pincode: null,
      address_lat: null,
      address_lng: null,
      google_place_id: null,
      city,
    });
  };

  const completeness = isStructuredAddressComplete({
    ...value,
    city,
  });

  const pinInvalid =
    pincode.trim().length > 0 && !INDIAN_PINCODE_RE.test(pincode.trim());

  return (
    <div className="space-y-3 rounded-xl border border-stone-200 bg-stone-50/70 p-4">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-stone-900">
            Delivery Address
          </h2>
          <p className="text-xs text-stone-500">
            Enter your complete address in India. City is synced with your
            selected city above.
          </p>
        </div>
        {value.address && (
          <button
            type="button"
            onClick={handleClear}
            className="text-xs text-red-600 hover:underline font-medium shrink-0"
          >
            Clear
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="sm:col-span-2">
          <label className="block text-xs font-medium text-stone-700 mb-1">
            Customer name <span className="text-red-600">*</span>
          </label>
          <input
            type="text"
            required
            value={customerName}
            onChange={(e) => {
              const next = e.target.value;
              setCustomerName(next);
              emitChange({ customerName: next });
            }}
            placeholder="Ravi Kumar"
            className="w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-stone-700 mb-1">
            House / flat number <span className="text-red-600">*</span>
          </label>
          <input
            type="text"
            required
            value={houseNo}
            onChange={(e) => {
              const next = e.target.value;
              setHouseNo(next);
              emitChange({ houseNo: next });
            }}
            placeholder="No. 45, Flat 4B"
            className="w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-stone-700 mb-1">
            Street name <span className="text-red-600">*</span>
          </label>
          <input
            type="text"
            required
            value={streetName}
            onChange={(e) => {
              const next = e.target.value;
              setStreetName(next);
              emitChange({ streetName: next });
            }}
            placeholder="5th Cross Road"
            className="w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-stone-700 mb-1">
            Area / locality <span className="text-red-600">*</span>
          </label>
          <input
            type="text"
            required
            value={locality}
            onChange={(e) => {
              const next = e.target.value;
              setLocality(next);
              emitChange({ locality: next });
            }}
            placeholder="Indiranagar"
            className="w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-stone-700 mb-1">
            Landmark <span className="text-stone-400 font-normal">(optional)</span>
          </label>
          <input
            type="text"
            value={landmark}
            onChange={(e) => {
              const next = e.target.value;
              setLandmark(next);
              emitChange({ landmark: next });
            }}
            placeholder="Near Indiranagar Metro Station"
            className="w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-stone-700 mb-1">
            State <span className="text-red-600">*</span>
          </label>
          <input
            type="text"
            required
            value={stateName}
            onChange={(e) => {
              const next = e.target.value;
              setStateName(next);
              emitChange({ stateName: next });
            }}
            placeholder="Karnataka"
            className="w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-stone-700 mb-1">
            PIN code <span className="text-red-600">*</span>
          </label>
          <input
            type="text"
            inputMode="numeric"
            maxLength={6}
            required
            value={pincode}
            onChange={(e) => {
              const next = e.target.value.replace(/\D/g, "").slice(0, 6);
              setPincode(next);
              emitChange({ pincode: next });
            }}
            placeholder="560038"
            className={`w-full rounded-xl border bg-white px-3.5 py-2 text-sm focus:outline-none focus:ring-2 ${
              pinInvalid
                ? "border-red-400 focus:border-red-500 focus:ring-red-100"
                : "border-stone-300 focus:border-orange-500 focus:ring-orange-100"
            }`}
          />
          {pinInvalid && (
            <p className="text-[11px] text-red-600 mt-1">
              Enter a valid 6-digit Indian PIN code starting with 1–9.
            </p>
          )}
        </div>
      </div>

      {value.address && (
        <div
          className={`rounded-xl border p-3 text-xs space-y-1 ${
            completeness.valid
              ? "border-emerald-200 bg-emerald-50 text-emerald-950"
              : "border-amber-200 bg-amber-50 text-amber-950"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold">
              {completeness.valid
                ? "Ready to save & order"
                : "Address incomplete"}
            </span>
            <span
              className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                completeness.valid
                  ? "bg-emerald-200 text-emerald-900"
                  : "bg-amber-200 text-amber-900"
              }`}
            >
              {completeness.valid ? "Complete" : "Missing fields"}
            </span>
          </div>
          <div className="text-stone-700">{value.address}</div>
          {!completeness.valid && (
            <div className="text-[11px] text-amber-900 pt-0.5">
              Missing: <strong>{completeness.missing.join(", ")}</strong>.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
