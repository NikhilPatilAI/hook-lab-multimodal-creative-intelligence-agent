import type { PublicReport } from "@/lib/api/types";
import { headline, momentTime } from "@/lib/share";

/**
 * The share card drawn by next/og (Satori): plain flexbox and inline styles only. Story is
 * 1080 x 1920 for Instagram Stories, wide is 1200 x 630 for link previews. Every number on it
 * comes from the API's public projection, with its interval and "predicted, not guaranteed".
 */
export function CardImage({ report, story }: { report: PublicReport | null; story: boolean }) {
  const h = report ? headline(report) : null;
  const scale = story ? 1.8 : 1;
  const px = (n: number) => `${Math.round(n * scale)}px`;
  const moments = report ? report.moments.slice(0, story ? 4 : 2) : [];
  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: px(56),
        background: "linear-gradient(160deg, #0e0f2c 0%, #1b1f6b 55%, #3b4cff 100%)",
        color: "#ffffff",
        fontFamily: "sans-serif",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", fontSize: px(30), fontWeight: 700, letterSpacing: "-0.02em" }}>
        Hook Lab
      </div>
      <div style={{ display: "flex", flexDirection: "column" }}>
        {h ? (
          <div style={{ display: "flex", flexDirection: "column" }}>
            <div style={{ display: "flex", fontSize: px(30), color: "#c9ceff" }}>{h.title}</div>
            <div style={{ display: "flex", alignItems: "baseline", marginTop: px(8) }}>
              <div style={{ display: "flex", fontSize: px(150), fontWeight: 800, letterSpacing: "-0.05em", lineHeight: 1 }}>{h.big}</div>
              {h.unit ? <div style={{ display: "flex", fontSize: px(48), marginLeft: px(14), color: "#c9ceff" }}>{h.unit}</div> : null}
            </div>
            {h.interval ? <div style={{ display: "flex", fontSize: px(28), marginTop: px(12), color: "#e6e9ff" }}>{h.interval}</div> : null}
          </div>
        ) : (
          <div style={{ display: "flex", fontSize: px(56), fontWeight: 700, letterSpacing: "-0.03em" }}>
            {report ? "First 5 seconds, checked" : "This link does not exist or was turned off"}
          </div>
        )}
        {moments.length > 0 ? (
          <div style={{ display: "flex", flexDirection: "column", marginTop: px(36) }}>
            {moments.map((m) => (
              <div key={`${m.label}-${m.t ?? "x"}`} style={{ display: "flex", fontSize: px(26), marginTop: px(10), color: "#ffffff" }}>
                <div style={{ display: "flex", width: px(110), color: "#c9ceff" }}>{momentTime(m.t)}</div>
                <div style={{ display: "flex", flex: 1 }}>{m.detail || m.label}</div>
              </div>
            ))}
          </div>
        ) : null}
      </div>
      <div
        style={{
          display: "flex",
          flexDirection: story ? "column" : "row",
          justifyContent: "space-between",
          gap: px(8),
          fontSize: px(22),
          color: "#c9ceff",
        }}
      >
        <div style={{ display: "flex" }}>Predicted, not guaranteed</div>
        <div style={{ display: "flex" }}>Check your hook at Hook Lab</div>
      </div>
    </div>
  );
}
