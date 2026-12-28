import { usePick, useT } from "./lens";
import { KIND_COLOURS } from "./MapCanvas";

/** One line under the map saying what every mark on it means. */
export function Legend({ showRisk }: { showRisk: boolean }) {
  const t = useT();
  const pick = usePick();
  const box = (fill: string, stroke = "#0b1a26", size = 12) => (
    <svg width="14" height="14" aria-hidden="true">
      <rect x={(14 - size) / 2} y={(14 - size) / 2} width={size} height={size} fill={fill} stroke={stroke} strokeWidth="1.5" />
    </svg>
  );
  return (
    <ul className="legend" aria-label="Map legend">
      <li>
        {box("#5fa8c9", "#0b1a26", 13)} {pick("Town", "Village")} <span className="muted">(fill = water stored)</span>
      </li>
      <li>
        <svg width="14" height="14" aria-hidden="true">
          <circle cx="7" cy="7" r="6" fill="#5fa8c9" stroke="#0b1a26" strokeWidth="1.5" />
          <circle cx="7" cy="7" r="2" fill="#0b1a26" />
        </svg>
        {t("Wind-trap Station")}
      </li>
      <li>
        <svg width="14" height="14" aria-hidden="true">
          <rect x="3" y="3" width="8" height="8" fill="#e0581a" stroke="#2a1205" strokeWidth="1.5" transform="rotate(45 7 7)" />
        </svg>
        {t("Spice field")}
      </li>
      <li>{box(KIND_COLOURS.spice, "#111", 10)} {t("Harvester")}</li>
      <li>{box(KIND_COLOURS.water, "#111", 10)} Tanker</li>
      <li>{box("#6e5c4d", "#6e5c4d")} {t("Rock (safe from worms)")}</li>
      <li>{box("#2a201b", "#2a201b")} {pick("Mountain", "Impassable terrain")}</li>
      <li>
        <svg width="14" height="14" aria-hidden="true">
          <circle cx="7" cy="7" r="6" fill="none" stroke="#fff0c8" strokeWidth="1.5" />
          <circle cx="7" cy="7" r="2.5" fill="#fff4d6" stroke="#1a1a1a" />
        </svg>
        {pick("Thumper", "Controlled blast")}
      </li>
      <li>
        <svg width="14" height="14" aria-hidden="true">
          <circle cx="7" cy="7" r="5.5" fill="rgba(60,0,10,0.8)" stroke="rgb(255,60,80)" strokeWidth="2" />
        </svg>
        {t("Worm surfaced")}
      </li>
      {showRisk && <li>{box("rgba(255, 30, 160, 0.8)", "rgba(255, 30, 160, 0.8)")} {t("Predicted worm risk")}</li>}
    </ul>
  );
}
