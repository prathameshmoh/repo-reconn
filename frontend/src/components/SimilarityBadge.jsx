import { Sparkles } from "lucide-react";

export default function SimilarityBadge({ score }) {
  const pct = Math.round(score * 100);

  return (
    <span
      title="Semantic similarity between your description and this repo"
      className="inline-flex items-center gap-1 rounded-full bg-[#ede7f6] px-2 py-0.5 text-xs font-semibold
                 text-[#6639ba] dark:bg-[#2d1f47] dark:text-[#c297ff]"
    >
      <Sparkles size={12} /> {pct}% match
    </span>
  );
}
