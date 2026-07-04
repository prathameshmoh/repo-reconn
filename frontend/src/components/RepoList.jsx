import { Lightbulb } from "lucide-react";
import RepoCard from "./RepoCard";
import EmptyState from "./EmptyState";
import Loader from "./Loader";

function LowConfidenceBanner({ message, suggestions }) {
  return (
    <div
      className="mb-4 flex gap-2 rounded-md border border-[#f0d68a] bg-[#fff8c5] px-3 py-2.5 text-sm text-[#6e5300]
                 dark:border-[#5c4a12] dark:bg-[#3b2f0c] dark:text-[#e3b341]"
    >
      <Lightbulb size={16} className="mt-0.5 shrink-0" />
      <div>
        <p className="font-medium">{message}</p>
        {suggestions?.length > 0 && (
          <ul className="mt-1 list-inside list-disc space-y-0.5">
            {suggestions.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

export default function RepoList({ results, loading, hasSearched, resultMeta }) {
  if (loading) return <Loader />;

  if (!hasSearched) {
    return (
      <EmptyState
        title="Find your next open-source starting point"
        message="Pick a domain, describe what you want to build, and let semantic search do the rest."
      />
    );
  }

  // Even with zero results (e.g. filters eliminated everything), always give
  // the person a concrete next step instead of a dead-end message.
  if (results.length === 0) {
    return (
      <div>
        {resultMeta?.message && (
          <LowConfidenceBanner message={resultMeta.message} suggestions={resultMeta.suggestions} />
        )}
        <EmptyState
          title="No repositories to show"
          message="Try loosening your filters or rephrasing your project description."
        />
      </div>
    );
  }

  return (
    <div>
      {resultMeta?.isLowConfidence && resultMeta?.message && (
        <LowConfidenceBanner message={resultMeta.message} suggestions={resultMeta.suggestions} />
      )}
      <div className="rounded-md border border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark px-4">
        {results.map((repo) => (
          <RepoCard key={repo.full_name} repo={repo} />
        ))}
      </div>
    </div>
  );
}
