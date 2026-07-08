import {
  Radar,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  ResponsiveContainer,
} from "recharts";
import { ACCENT, SUBSCORE_LABELS } from "../constants";

export default function SubscoreRadar({ subScores }) {
  const data = Object.entries(subScores).map(([key, value]) => ({
    dimension: SUBSCORE_LABELS[key],
    score: value.score,
  }));

  return (
    <ResponsiveContainer width="100%" height={340}>
      <RadarChart data={data} outerRadius="75%">
        <PolarGrid stroke="#B0B7C0" />
        <PolarAngleAxis dataKey="dimension" tick={{ fontSize: 12, fill: "#3A3F47" }} />
        <PolarRadiusAxis angle={90} domain={[0, 100]} tick={{ fontSize: 10, fill: "#8A8F98" }} />
        <Radar
          name="Score"
          dataKey="score"
          stroke={ACCENT}
          fill={ACCENT}
          fillOpacity={0.28}
          strokeWidth={2}
        />
      </RadarChart>
    </ResponsiveContainer>
  );
}
