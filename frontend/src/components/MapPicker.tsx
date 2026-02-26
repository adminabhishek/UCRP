import { useEffect, useRef, useState } from "react";

const LEAFLET_CSS_ID = "ucrp-leaflet-css";
const LEAFLET_SCRIPT_ID = "ucrp-leaflet-script";
const LEAFLET_CSS_URL = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
const LEAFLET_SCRIPT_URL = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";

declare global {
  interface Window {
    L?: {
      map: (element: HTMLElement) => any;
      tileLayer: (url: string, options: Record<string, unknown>) => { addTo: (map: any) => void };
      marker: (coords: [number, number]) => { addTo: (map: any) => any; setLatLng: (coords: [number, number]) => void };
    };
  }
}

function ensureLeafletAssets(): Promise<void> {
  return new Promise((resolve, reject) => {
    if (!document.getElementById(LEAFLET_CSS_ID)) {
      const link = document.createElement("link");
      link.id = LEAFLET_CSS_ID;
      link.rel = "stylesheet";
      link.href = LEAFLET_CSS_URL;
      document.head.appendChild(link);
    }

    if (window.L) {
      resolve();
      return;
    }

    const existingScript = document.getElementById(LEAFLET_SCRIPT_ID) as HTMLScriptElement | null;
    if (existingScript) {
      existingScript.addEventListener("load", () => resolve(), { once: true });
      existingScript.addEventListener("error", () => reject(new Error("Failed to load map script.")), { once: true });
      return;
    }

    const script = document.createElement("script");
    script.id = LEAFLET_SCRIPT_ID;
    script.src = LEAFLET_SCRIPT_URL;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Failed to load map script."));
    document.body.appendChild(script);
  });
}

export default function MapPicker(props: {
  value: { lat: number; lng: number } | null;
  onChange: (coords: { lat: number; lng: number }) => void;
}) {
  const { value, onChange } = props;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<any>(null);
  const markerRef = useRef<any>(null);
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    let disposed = false;

    const boot = async () => {
      try {
        await ensureLeafletAssets();
        if (disposed || !containerRef.current || !window.L) return;

        if (!mapRef.current) {
          const defaultCoords: [number, number] = value ? [value.lat, value.lng] : [20.5937, 78.9629];
          mapRef.current = window.L.map(containerRef.current);
          window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: "&copy; OpenStreetMap contributors",
          }).addTo(mapRef.current);
          mapRef.current.setView(defaultCoords, value ? 14 : 5);

          mapRef.current.on("click", (event: { latlng: { lat: number; lng: number } }) => {
            const coords: [number, number] = [event.latlng.lat, event.latlng.lng];
            if (!markerRef.current) {
              markerRef.current = window.L?.marker(coords).addTo(mapRef.current);
            } else {
              markerRef.current.setLatLng(coords);
            }
            onChange({ lat: coords[0], lng: coords[1] });
          });
        }

        if (value && mapRef.current) {
          const coords: [number, number] = [value.lat, value.lng];
          if (!markerRef.current) {
            markerRef.current = window.L?.marker(coords).addTo(mapRef.current);
          } else {
            markerRef.current.setLatLng(coords);
          }
          mapRef.current.setView(coords, 14);
        }
      } catch (error) {
        setLoadError(error instanceof Error ? error.message : "Unable to load map.");
      }
    };

    void boot();

    return () => {
      disposed = true;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
        markerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (!value || !mapRef.current || !window.L) return;
    const coords: [number, number] = [value.lat, value.lng];
    if (!markerRef.current) {
      markerRef.current = window.L.marker(coords).addTo(mapRef.current);
    } else {
      markerRef.current.setLatLng(coords);
    }
    mapRef.current.setView(coords, 16);
  }, [value?.lat, value?.lng]);

  return (
    <div className="map-picker-wrap">
      {loadError && <p className="error">{loadError}</p>}
      <div ref={containerRef} className="map-picker-canvas" />
    </div>
  );
}
