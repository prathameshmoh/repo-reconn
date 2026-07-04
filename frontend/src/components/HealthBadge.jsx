import { HeartPulse } from "lucide-react";

function classesForScore(score) {
  if (score >= 75) {
    return "text-[#1a7f37] bg-[#dafbe1] dark:text-[#3fb950] dark:bg-[#0f2f1a]";
  }
  if (score >= 45) {
    return "text-[#9a6700] bg-[#fff8c5] dark:text-[#d29922] dark:bg-[#3b2f0c]";
  }
  return "text-[#cf222e] bg-[#ffebe9] dark:text-[#f85149] dark:bg-[#3b0d0d]";
}

export default function HealthBadge({ health }) {
  const cls = classesForScore(health.total);
  const tooltip = `Health breakdown — recency: ${health.recency_score}, popularity: ${health.popularity_score}, issue ratio: ${health.issue_ratio_score}, docs: ${health.documentation_score}, license: ${health.license_score}${
    health.archived_penalty ? `, archived penalty: -${health.archived_penalty}` : ""
  }`;

  return (
    <span
      title={tooltip}
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${cls}`}
    >
      <HeartPulse size={12} /> {health.total}
    </span>
  );
}
