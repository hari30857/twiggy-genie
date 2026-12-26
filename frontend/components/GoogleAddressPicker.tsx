"use client";

import { useEffect, useRef, useState } from "react";
import type { StructuredAddress } from "@/lib/types";

interface AddressComponent {
  longText?: string;
  shortText?: string;
  types?: string[];
}

interface PlacePrediction {
  placeId?: string;
  text?: { text?: string };
  mainText?: { text?: string };
  secondaryText?: { text?: string };
  toPlace: () => {
    fetchFields: (opts: { fields: string[] }) => Promise<{
      place: {
        id?: string;
        formattedAddress?: string;
        addressComponents?: AddressComponent[];
        location?: { lat: () => number; lng: () => number };
      };
    }>;
  };
}

interface MapsApi {
  Map: new (
    el: HTMLElement,
    opts: {
      center: { lat: number; lng: number };
      zoom: number;
      mapTypeControl?: boolean;
      streetViewControl?: boolean;
      fullscreenControl?: boolean;
    }
  ) => {
    setCenter: (pos: { lat: number; lng: number }) => void;
    setZoom: (z: number) => void;
  };
  Marker: new (opts: {
    position: { lat: number; lng: number };
    map: unknown;
    title?: string;
  }) => {
    setPosition: (pos: { lat: number; lng: number }) => void;
  };
  importLibrary?: (name: string) => Promise<Record<string, unknown>>;
  places?: {
    AutocompleteSuggestion?: {
      fetchAutocompleteSuggestions: (req: {
        input: string;
        includedRegionCodes?: string[];
      }) => Promise<{
        suggestions?: Array<{ placePrediction?: PlacePrediction }>;
      }>;
    };
  };
}

declare global {
  interface Window {
    google?: {
      maps?: MapsApi;
    };
    gm_authFailure?: () => void;
  }
}

function formatGoogleMapsError(
  err: unknown,
  context: "load" | "autocomplete" | "details"
): string {
  const raw =
    err instanceof Error
      ? err.message
      : typeof err === "string"
      ? err
      : "";
  const lower = raw.toLowerCase();

  if (
    lower.includes("not activated") ||
    lower.includes("places_api") ||
    lower.includes("places api") ||
    lower.includes("permission_denied") ||
    lower.includes("request_denied")
  ) {
    return "Google Places API (New) denied the request. In Google Cloud Console, enable both 'Maps JavaScript API' and 'Places API (New)', verify billing is enabled, and check API key restrictions.";
  }
  if (lower.includes("referer") || lower.includes("referrer")) {
    return "This site's origin is blocked by Google Maps API key HTTP referrer restrictions. Add your local (http://localhost:3000/*) and deployed Vercel origins in Google Cloud Console.";
  }
  if (lower.includes("invalidkey") || lower.includes("invalid key") || lower.includes("api_key_invalid")) {
    return "The configured NEXT_PUBLIC_GOOGLE_MAPS_API_KEY was rejected as invalid by Google Maps. Check the key value and restart/rebuild Next.js.";
  }
  if (lower.includes("billing")) {
    return "Google Maps billing is not enabled for this API key's Google Cloud project.";
  }
  if (lower.includes("quota") || lower.includes("over_query_limit") || lower.includes("resource_exhausted")) {
    return "Google Maps / Places API quota limit reached. Try again later or check your Google Cloud quota settings.";
  }
  if (raw.trim()) {
    const label =
      context === "autocomplete"
        ? "Google Places autocomplete failed"
        : context === "details"
        ? "Could not load selected place details"
        : "Google Maps failed to initialize";
    return `${label}: ${raw.trim()}`;
  }
  if (context === "autocomplete") {
    return "Google Places autocomplete failed. Verify 'Places API (New)' is enabled, billing is active, and HTTP referrer restrictions allow this origin.";
  }
  if (context === "details") {
    return "Could not fetch place details from Google Places. Please try selecting another suggestion.";
  }
  return "Failed to initialize Google Maps JavaScript API.";
}

let mapsScriptPromise: Promise<void> | null = null;

function loadGoogleMapsScript(apiKey: string): Promise<void> {
  if (typeof window === "undefined") {
    return Promise.reject(new Error("Browser environment required."));
  }
  if (window.google?.maps?.importLibrary || window.google?.maps?.places) {
    return Promise.resolve();
  }
  if (mapsScriptPromise) return mapsScriptPromise;

  mapsScriptPromise = new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(
      'script[data-twiggy-google-maps="true"]'
    );
    if (existing) {
      existing.addEventListener("load", () => resolve());
      existing.addEventListener("error", () =>
        reject(new Error("Failed to load Google Maps JavaScript API."))
      );
      return;
    }

    const script = document.createElement("script");
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(
      apiKey
    )}&libraries=places&v=weekly&loading=async`;
    script.async = true;
    script.defer = true;
    script.dataset.twiggyGoogleMaps = "true";
    script.onload = () => resolve();
    script.onerror = () => {
      mapsScriptPromise = null;
      reject(
        new Error(
          "Could not load Google Maps. Check NEXT_PUBLIC_GOOGLE_MAPS_API_KEY and website referrer restrictions."
        )
      );
    };
    document.head.appendChild(script);
  });

  return mapsScriptPromise;
}

function getComponent(
  components: AddressComponent[],
  ...types: string[]
): string | null {
  for (const type of types) {
    const found = components.find((c) => c.types?.includes(type));
    if (found?.longText?.trim()) return found.longText.trim();
  }
  return null;
}

function extractAddressFromComponents(
  components: AddressComponent[]
): {
  street: string | null;
  locality: string | null;
  city: string | null;
  state: string | null;
  pincode: string | null;
} {
  const streetParts = [
    getComponent(components, "subpremise"),
    getComponent(components, "premise"),
    getComponent(components, "street_number"),
    getComponent(components, "route"),
  ].filter(Boolean) as string[];

  const street = streetParts.length > 0 ? streetParts.join(", ") : null;
  const locality = getComponent(
    components,
    "sublocality_level_1",
    "sublocality_level_2",
    "sublocality",
    "neighborhood"
  );
  const city = getComponent(
    components,
    "locality",
    "administrative_area_level_3",
    "administrative_area_level_2"
  );
  const state = getComponent(components, "administrative_area_level_1");
  const pincode = getComponent(components, "postal_code");

  return { street, locality, city, state, pincode };
}

export function isStructuredAddressComplete(
  addr: Pick<
    StructuredAddress,
    | "address"
    | "address_street"
    | "address_locality"
    | "address_pincode"
    | "address_lat"
    | "address_lng"
    | "google_place_id"
  >
): { valid: boolean; missing: string[] } {
  const missing: string[] = [];
  if (!addr.address?.trim()) missing.push("formatted address");
  if (!addr.address_street?.trim() && !addr.address_locality?.trim()) {
    missing.push("street or locality");
  }
  if (!addr.address_pincode || !/^\d{6}$/.test(addr.address_pincode.trim())) {
    missing.push("6-digit PIN code");
  }
  if (
    addr.address_lat == null ||
    addr.address_lng == null ||
    Number.isNaN(addr.address_lat) ||
    Number.isNaN(addr.address_lng)
  ) {
    missing.push("map coordinates");
  }
  if (!addr.google_place_id?.trim()) {
    missing.push("Google Place ID");
  }
  return { valid: missing.length === 0, missing };
}

export function GoogleAddressPicker({
  value,
  onChange,
}: {
  value: StructuredAddress;
  onChange: (next: StructuredAddress) => void;
}) {
  const apiKey = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY || "";
  const [query, setQuery] = useState(value.address || "");
  const [suggestions, setSuggestions] = useState<PlacePrediction[]>([]);
  const [open, setOpen] = useState(false);
  const [ready, setReady] = useState(false);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);
  const [selecting, setSelecting] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [suggestionError, setSuggestionError] = useState<string | null>(null);
  const [hasSearched, setHasSearched] = useState(false);

  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapsLibRef = useRef<{
    Map?: MapsApi["Map"];
    Marker?: MapsApi["Marker"];
  } | null>(null);
  const mapInstanceRef = useRef<{
    setCenter: (pos: { lat: number; lng: number }) => void;
    setZoom: (z: number) => void;
  } | null>(null);
  const markerInstanceRef = useRef<{
    setPosition: (pos: { lat: number; lng: number }) => void;
  } | null>(null);
  const autocompleteApiRef = useRef<{
    fetchAutocompleteSuggestions: (req: {
      input: string;
      includedRegionCodes?: string[];
    }) => Promise<{
      suggestions?: Array<{ placePrediction?: PlacePrediction }>;
    }>;
  } | null>(null);

  useEffect(() => {
    if (!apiKey) return;
    let active = true;
    const prevAuthFailure = window.gm_authFailure;

    window.gm_authFailure = () => {
      if (active) {
        setReady(false);
        setSuggestions([]);
        setLoadError(
          "Google Maps authentication failed (gm_authFailure). Check NEXT_PUBLIC_GOOGLE_MAPS_API_KEY, billing, HTTP referrer restrictions (e.g. http://localhost:3000/*), and that both 'Maps JavaScript API' and 'Places API (New)' are enabled."
        );
      }
      if (typeof prevAuthFailure === "function") {
        prevAuthFailure();
      }
    };

    loadGoogleMapsScript(apiKey)
      .then(async () => {
        if (!active || !window.google?.maps) return;
        const maps = window.google.maps;

        if (maps.importLibrary) {
          const [mapsLib, placesLib] = await Promise.all([
            maps.importLibrary("maps") as Promise<{
              Map?: MapsApi["Map"];
              Marker?: MapsApi["Marker"];
            }>,
            maps.importLibrary("places") as Promise<{
              AutocompleteSuggestion?: typeof autocompleteApiRef.current;
            }>,
          ]);
          mapsLibRef.current = {
            Map: mapsLib.Map || maps.Map,
            Marker: mapsLib.Marker || maps.Marker,
          };
          autocompleteApiRef.current =
            placesLib.AutocompleteSuggestion ||
            maps.places?.AutocompleteSuggestion ||
            null;
        } else {
          mapsLibRef.current = {
            Map: maps.Map,
            Marker: maps.Marker,
          };
          autocompleteApiRef.current =
            maps.places?.AutocompleteSuggestion || null;
        }

        if (!autocompleteApiRef.current) {
          if (active) {
            setLoadError(
              "Google Places AutocompleteSuggestion is unavailable. Ensure 'Places API (New)' is enabled in Google Cloud Console for this API key."
            );
          }
          return;
        }

        if (active) {
          setReady(true);
          setLoadError(null);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setLoadError(formatGoogleMapsError(err, "load"));
        }
      });

    return () => {
      active = false;
      window.gm_authFailure = prevAuthFailure;
    };
  }, [apiKey]);

  useEffect(() => {
    if (
      !ready ||
      !mapContainerRef.current ||
      value.address_lat == null ||
      value.address_lng == null ||
      !window.google?.maps
    ) {
      return;
    }

    const MapCtor = mapsLibRef.current?.Map || window.google.maps.Map;
    const MarkerCtor = mapsLibRef.current?.Marker || window.google.maps.Marker;
    if (!MapCtor || !MarkerCtor) {
      return;
    }

    const position = { lat: value.address_lat, lng: value.address_lng };

    if (!mapInstanceRef.current) {
      const map = new MapCtor(mapContainerRef.current, {
        center: position,
        zoom: 16,
        mapTypeControl: false,
        streetViewControl: false,
        fullscreenControl: false,
      });
      const marker = new MarkerCtor({
        position,
        map,
        title: value.address || "Selected delivery address",
      });
      mapInstanceRef.current = map;
      markerInstanceRef.current = marker;
    } else {
      mapInstanceRef.current.setCenter(position);
      mapInstanceRef.current.setZoom(16);
      markerInstanceRef.current?.setPosition(position);
    }
  }, [ready, value.address_lat, value.address_lng, value.address]);

  useEffect(() => {
    if (!ready || !autocompleteApiRef.current || !open) return;
    const trimmed = query.trim();
    if (trimmed.length < 3) {
      return;
    }

    let cancelled = false;
    const timer = setTimeout(async () => {
      setLoadingSuggestions(true);
      setSuggestionError(null);
      try {
        const res =
          await autocompleteApiRef.current!.fetchAutocompleteSuggestions({
            input: trimmed,
            includedRegionCodes: ["in"],
          });
        if (!cancelled) {
          const preds = (res.suggestions || [])
            .map((s) => s.placePrediction)
            .filter((p): p is PlacePrediction => Boolean(p));
          setSuggestions(preds);
          setHasSearched(true);
        }
      } catch (err: unknown) {
        if (!cancelled) {
          setSuggestions([]);
          setHasSearched(true);
          setSuggestionError(formatGoogleMapsError(err, "autocomplete"));
        }
      } finally {
        if (!cancelled) {
          setLoadingSuggestions(false);
        }
      }
    }, 280);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, ready, open]);

  const handleSelectPrediction = async (prediction: PlacePrediction) => {
    setSelecting(true);
    setOpen(false);
    setLoadError(null);
    setSuggestionError(null);
    try {
      const placeObj = prediction.toPlace();
      const { place } = await placeObj.fetchFields({
        fields: ["id", "formattedAddress", "addressComponents", "location"],
      });

      const components = place.addressComponents || [];
      const extracted = extractAddressFromComponents(components);
      const formatted =
        place.formattedAddress?.trim() || prediction.text?.text?.trim() || "";
      const lat = place.location ? place.location.lat() : null;
      const lng = place.location ? place.location.lng() : null;

      setQuery(formatted);
      setSuggestions([]);
      setHasSearched(false);
      onChange({
        address: formatted || null,
        address_street: extracted.street,
        address_locality: extracted.locality,
        address_state: extracted.state,
        address_pincode: extracted.pincode,
        address_lat: lat,
        address_lng: lng,
        google_place_id: place.id || prediction.placeId || null,
        city: extracted.city || undefined,
      });
    } catch (err: unknown) {
      setLoadError(formatGoogleMapsError(err, "details"));
    } finally {
      setSelecting(false);
    }
  };

  const handleClear = () => {
    setQuery("");
    setSuggestions([]);
    setOpen(false);
    setSuggestionError(null);
    setHasSearched(false);
    mapInstanceRef.current = null;
    markerInstanceRef.current = null;
    onChange({
      address: null,
      address_street: null,
      address_locality: null,
      address_state: null,
      address_pincode: null,
      address_lat: null,
      address_lng: null,
      google_place_id: null,
    });
  };

  const completeness = isStructuredAddressComplete(value);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <label className="block text-sm font-medium text-stone-700">
          Delivery address (India — Google Places Autocomplete)
        </label>
        {value.address && (
          <button
            type="button"
            onClick={handleClear}
            className="text-xs text-red-600 hover:underline font-medium"
          >
            Clear address
          </button>
        )}
      </div>

      {!apiKey && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
          <strong>Google Maps API key not configured.</strong> Set{" "}
          <code className="bg-amber-100 px-1 rounded">
            NEXT_PUBLIC_GOOGLE_MAPS_API_KEY
          </code>{" "}
          in <code>.env.local</code> (local) or Vercel project environment
          variables to enable India address autocomplete and map preview.
        </div>
      )}

      {loadError && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700">
          {loadError}
        </div>
      )}

      <div className="relative">
        <input
          type="text"
          value={query}
          onChange={(e) => {
            const nextVal = e.target.value;
            setQuery(nextVal);
            setOpen(true);
            setSuggestionError(null);
            if (nextVal.trim().length < 3) {
              setSuggestions([]);
              setHasSearched(false);
            }
            // If the user edits the text manually without selecting a suggestion,
            // invalidate the previously verified coordinates & Place ID so backend
            // validation enforces selecting a complete verified address.
            if (value.google_place_id) {
              onChange({
                address: e.target.value.trim() || null,
                address_street: null,
                address_locality: null,
                address_state: null,
                address_pincode: null,
                address_lat: null,
                address_lng: null,
                google_place_id: null,
              });
            }
          }}
          onFocus={() => setOpen(true)}
          placeholder="Search flat/house no., street, area, PIN code..."
          autoComplete="off"
          className="w-full rounded-xl border border-stone-300 px-3.5 py-2.5 text-sm focus:border-orange-500 focus:outline-none focus:ring-2 focus:ring-orange-100"
        />

        {(loadingSuggestions || selecting) && (
          <div className="absolute right-3 top-2.5 text-xs text-stone-400">
            {selecting ? "Loading place..." : "Searching..."}
          </div>
        )}

        {suggestionError && (
          <div
            role="alert"
            className="mt-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
          >
            {suggestionError}
          </div>
        )}

        {open &&
          !loadingSuggestions &&
          !selecting &&
          !suggestionError &&
          hasSearched &&
          query.trim().length >= 3 &&
          suggestions.length === 0 && (
            <div className="mt-1 rounded-xl border border-stone-200 bg-stone-50 px-3.5 py-2 text-xs text-stone-600">
              No matching Google Places suggestions found. Try a street name,
              landmark, or 6-digit PIN code.
            </div>
          )}

        {open && suggestions.length > 0 && (
          <ul className="absolute z-20 mt-1 w-full rounded-xl border border-stone-200 bg-white shadow-lg max-h-60 overflow-y-auto divide-y divide-stone-100">
            {suggestions.map((pred, idx) => {
              const main =
                pred.mainText?.text || pred.text?.text || "Address suggestion";
              const secondary = pred.secondaryText?.text || "";
              return (
                <li key={pred.placeId || idx}>
                  <button
                    type="button"
                    onClick={() => handleSelectPrediction(pred)}
                    className="w-full text-left px-3.5 py-2.5 hover:bg-orange-50 transition"
                  >
                    <div className="text-sm font-medium text-stone-900">
                      {main}
                    </div>
                    {secondary && (
                      <div className="text-xs text-stone-500">{secondary}</div>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {value.address && (
        <div
          className={`rounded-xl border p-3.5 text-xs space-y-2 ${
            completeness.valid
              ? "border-emerald-200 bg-emerald-50"
              : "border-amber-200 bg-amber-50"
          }`}
        >
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="font-semibold text-stone-900">
                {completeness.valid
                  ? "Selected Complete Delivery Address"
                  : "Address Incomplete — Please Select a Specific Street Address"}
              </div>
              <div className="text-stone-700 mt-0.5">{value.address}</div>
            </div>
            <span
              className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                completeness.valid
                  ? "bg-emerald-200 text-emerald-900"
                  : "bg-amber-200 text-amber-900"
              }`}
            >
              {completeness.valid ? "Verified" : "Incomplete"}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-1 text-[11px] text-stone-600">
            <div>
              <span className="font-medium text-stone-800">Street:</span>{" "}
              {value.address_street || "—"}
            </div>
            <div>
              <span className="font-medium text-stone-800">Locality:</span>{" "}
              {value.address_locality || "—"}
            </div>
            <div>
              <span className="font-medium text-stone-800">State:</span>{" "}
              {value.address_state || "—"}
            </div>
            <div>
              <span className="font-medium text-stone-800">PIN Code:</span>{" "}
              {value.address_pincode || "—"}
            </div>
            <div className="col-span-2 sm:col-span-2">
              <span className="font-medium text-stone-800">Place ID:</span>{" "}
              <code className="text-[10px]">
                {value.google_place_id
                  ? `${value.google_place_id.slice(0, 22)}…`
                  : "—"}
              </code>
            </div>
          </div>

          {!completeness.valid && (
            <div className="text-[11px] text-amber-900 pt-1">
              Missing: <strong>{completeness.missing.join(", ")}</strong>. Choose
              a complete address from the dropdown suggestions above.
            </div>
          )}
        </div>
      )}

      {ready && value.address_lat != null && value.address_lng != null && (
        <div className="rounded-xl overflow-hidden border border-stone-200">
          <div
            ref={mapContainerRef}
            className="h-52 w-full bg-stone-100"
            aria-label="Selected delivery location map"
          />
          <div className="bg-stone-50 px-3 py-1.5 text-[11px] text-stone-500 flex justify-between">
            <span>Map preview</span>
            <span>
              {value.address_lat.toFixed(5)}, {value.address_lng.toFixed(5)}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
