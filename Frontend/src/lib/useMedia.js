import { useSyncExternalStore } from "react";

// Mengikuti media query secara langsung (mis. "(min-width: 1024px)" = breakpoint `lg` Tailwind).
// Dibuat ulang otomatis saat lebar viewport berubah, termasuk karena zoom peramban.
export function useMedia(query) {
  return useSyncExternalStore(
    (cb) => {
      const m = window.matchMedia(query);
      m.addEventListener("change", cb);
      return () => m.removeEventListener("change", cb);
    },
    () => window.matchMedia(query).matches,
    () => false,
  );
}
