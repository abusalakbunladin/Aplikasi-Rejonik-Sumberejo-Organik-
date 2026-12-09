import { formatRupiahRingkas } from "../utils.js";

const NAMA_BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];

function labelDefault(item, field) {
  if (field === "bulan") return NAMA_BULAN[Number(String(item.bulan).slice(5, 7)) - 1] ?? item.bulan;
  if (field === "tanggal") return String(item.tanggal ?? "").slice(-2);
  return String(item[field] ?? "");
}

// Grafik SVG tanpa library. Nilai negatif digambar di bawah garis dasar dan diberi tanda ▼, bukan dibedakan lewat warna saja.
export default function GrafikBatang({
  data = [],
  valueField = "bersih",
  labelField = "bulan",
  label,
  onPilih,
  formatNilai = formatRupiahRingkas,
  tinggi = 270,
}) {
  const lebar = 960;
  const atas = 24;
  const dasar = Math.round(tinggi * 0.58);
  const bawah = tinggi - 42;
  const nilai = data.map((item) => item?.[valueField] === null || item?.[valueField] === undefined ? null : Number(item[valueField]));
  const maksimum = Math.max(1, ...nilai.filter((v) => v !== null).map(Math.abs));
  const lebarSlot = data.length ? lebar / data.length : lebar;
  const lebarBatang = Math.max(5, Math.min(42, lebarSlot * 0.62));
  const ruangAtas = dasar - atas;
  const ruangBawah = bawah - dasar;

  return (
    <div className="w-full overflow-x-auto rounded-lg border border-quaternary/15 bg-white p-3">
      {label && <p className="mb-2 text-sm font-semibold text-accentThrd">{label}</p>}
      {data.length === 0 ? (
        <p className="py-8 text-center text-sm text-quaternary">Belum ada data grafik.</p>
      ) : (
        <svg
          role="group"
          aria-label={label || "Grafik batang penjualan bersih"}
          viewBox={`0 0 ${lebar} ${tinggi}`}
          width="100%"
          height={tinggi}
          preserveAspectRatio="xMidYMid meet"
          className="min-w-[560px]"
        >
          <line x1="0" y1={dasar} x2={lebar} y2={dasar} stroke="currentColor" strokeOpacity=".55" strokeWidth="1.5" />
          {data.map((item, indeks) => {
            const v = nilai[indeks];
            const x = indeks * lebarSlot + (lebarSlot - lebarBatang) / 2;
            const tinggiBatang = v === null ? 0 : (Math.abs(v) / maksimum) * (v < 0 ? ruangBawah : ruangAtas);
            const y = v !== null && v < 0 ? dasar : dasar - tinggiBatang;
            const caption = labelDefault(item, labelField);
            const nilaiTeks = v === null ? "belum ada data" : formatNilai(v);
            const aria = `${caption}: ${nilaiTeks}${v !== null && v < 0 ? ", negatif" : ""}. ${onPilih ? "Buka rincian" : ""}`;
            const pilih = () => onPilih?.(item);
            return (
              <g
                key={`${caption}-${indeks}`}
                role={onPilih ? "button" : undefined}
                tabIndex={onPilih ? 0 : undefined}
                aria-label={aria}
                onClick={pilih}
                onKeyDown={(event) => {
                  if (!onPilih || (event.key !== "Enter" && event.key !== " ")) return;
                  event.preventDefault();
                  pilih();
                }}
                className={onPilih ? "group cursor-pointer outline-none focus-visible:opacity-100" : undefined}
              >
                <title>{`${caption}: ${nilaiTeks}`}</title>
                {onPilih && <rect x={x - (lebarSlot - lebarBatang) / 2 + 2} y="3" width={Math.max(1, lebarSlot - 4)} height={tinggi - 6} rx="4" fill="none" stroke="currentColor" strokeWidth="2" opacity="0" className="group-focus-visible:opacity-100" />}
                {v !== null && <rect
                  x={x}
                  y={v < 0 ? dasar + 1 : y}
                  width={lebarBatang}
                  height={Math.max(1, tinggiBatang)}
                  rx="3"
                  fill="currentColor"
                  className={v < 0 ? "text-red-500" : "text-secondary"}
                  opacity=".88"
                />}
                {v !== null && v < 0 && (
                  <text x={x + lebarBatang / 2} y={Math.min(bawah + 16, dasar + tinggiBatang + 17)} textAnchor="middle" fontSize="13" fill="currentColor">
                    ▼
                  </text>
                )}
                {v !== null && v > 0 && (
                  <text x={x + lebarBatang / 2} y={Math.max(14, y - 5)} textAnchor="middle" fontSize="10" fill="currentColor">
                    ▲
                  </text>
                )}
                <text x={x + lebarBatang / 2} y={tinggi - 10} textAnchor="middle" fontSize="12" fill="currentColor">
                  {caption}
                </text>
              </g>
            );
          })}
        </svg>
      )}
      <p className="mt-1 text-xs text-quaternary/80">Batang di bawah garis dasar dan tanda ▼ menunjukkan nilai negatif.</p>
    </div>
  );
}
