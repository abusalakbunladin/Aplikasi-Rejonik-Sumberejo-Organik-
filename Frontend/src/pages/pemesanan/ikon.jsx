// Ikon garis sederhana (gaya Lucide, sama dengan nama ikon di desain Figma).
const JALUR = {
  "arrow-right": ["M5 12h14", "m12 5 7 7-7 7"],
  "arrow-left": ["m12 19-7-7 7-7", "M19 12H5"],
  check: ["M20 6 9 17l-5-5"],
  plus: ["M5 12h14", "M12 5v14"],
  hash: ["M4 9h16", "M4 15h16", "M10 3 8 21", "M16 3l-2 18"],
  "chevron-down": ["m6 9 6 6 6-6"],
  "message-circle": ["M7.9 20A9 9 0 1 0 4 16.1L2 22Z"],
  info: ["M12 16v-4", "M12 8h.01"],
  lock: ["M7 11V7a5 5 0 0 1 10 0v4"],
  "map-pin": [
    "M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0",
  ],
  truck: [
    "M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2",
    "M15 18H9",
    "M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14",
  ],
  trash: [
    "M3 6h18",
    "M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6",
    "M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2",
    "M10 11v6",
    "M14 11v6",
  ],
  package: [
    "M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z",
    "M12 22V12",
    "m3.3 7 7.703 4.734a2 2 0 0 0 1.994 0L20.7 7",
    "m7.5 4.27 9 5.15",
  ],
};

export default function Ikon({ nama, className = "size-5", tebal = 2 }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={tebal}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
    >
      {JALUR[nama].map((d) => (
        <path key={d} d={d} />
      ))}
      {nama === "truck" && (
        <>
          <circle cx="17" cy="18" r="2" />
          <circle cx="7" cy="18" r="2" />
        </>
      )}
      {nama === "map-pin" && <circle cx="12" cy="10" r="3" />}
      {nama === "info" && <circle cx="12" cy="12" r="10" />}
      {nama === "lock" && (
        <rect width="18" height="11" x="3" y="11" rx="2" ry="2" />
      )}
    </svg>
  );
}
