import { Star, GitFork, CircleDot, Scale, Clock, Archive, Sparkles, GitBranch } from "lucide-react";
import HealthBadge from "./HealthBadge";
import SimilarityBadge from "./SimilarityBadge";

function formatCount(n) {
  if (n >= 1000) return `${(n / 1000).toFixed(1).replace(/\.0$/, "")}k`;
  return String(n);
}

function timeAgo(isoString) {
  if (!isoString) return "unknown";
  const date = new Date(isoString);
  const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
  const units = [
    ["year", 31536000],
    ["month", 2592000],
    ["day", 86400],
    ["hour", 3600],
    ["minute", 60],
  ];
  for (const [name, secs] of units) {
    const value = Math.floor(seconds / secs);
    if (value >= 1) return `${value} ${name}${value > 1 ? "s" : ""} ago`;
  }
  return "just now";
}

export default function RepoCard({ repo }) {
  return (
    <article className="border-b border-border dark:border-border-dark py-5 first:pt-0 last:border-b-0">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <a
          href={repo.html_url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-lg font-semibold text-link dark:text-link-dark hover:underline break-all"
        >
          {repo.full_name}
        </a>

        <div className="flex items-center gap-1.5">
          {repo.is_fork && (
            <span className="inline-flex items-center gap-1 rounded-full border border-border dark:border-border-dark
                              px-2 py-0.5 text-xs font-medium text-fg-muted dark:text-fg-dark-muted">
              <GitBranch size={12} /> Fork
            </span>
          )}
          {repo.archived && (
            <span className="inline-flex items-center gap-1 rounded-full border border-border dark:border-border-dark
                              px-2 py-0.5 text-xs font-medium text-fg-muted dark:text-fg-dark-muted">
              <Archive size={12} /> Archived
            </span>
          )}
        </div>
      </div>

      {repo.description && (
        <p className="mt-1 text-sm text-fg-muted dark:text-fg-dark-muted">{repo.description}</p>
      )}

      {repo.topics?.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {repo.topics.slice(0, 6).map((topic) => (
            <span key={topic} className="topic-pill">
              {topic}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-fg-muted dark:text-fg-dark-muted">
        {repo.language && (
          <span className="inline-flex items-center gap-1.5">
            <span
              className="inline-block h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: repo.language_color || "#8b949e" }}
            />
            {repo.language}
          </span>
        )}
        <span className="inline-flex items-center gap-1">
          <Star size={14} /> {formatCount(repo.stars)}
        </span>
        <span className="inline-flex items-center gap-1">
          <GitFork size={14} /> {formatCount(repo.forks)}
        </span>
        <span className="inline-flex items-center gap-1">
          <CircleDot size={14} /> {formatCount(repo.open_issues)} issues
        </span>
        {repo.license_name && (
          <span className="inline-flex items-center gap-1">
            <Scale size={14} /> {repo.license_name}
          </span>
        )}
        <span className="inline-flex items-center gap-1">
          <Clock size={14} /> Updated {timeAgo(repo.pushed_at)}
        </span>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <SimilarityBadge score={repo.similarity_score} />
        <HealthBadge health={repo.health} />
        {repo.explanation_source === "template" && (
          <span className="text-[11px] text-fg-muted dark:text-fg-dark-muted">(template explanation)</span>
        )}
      </div>

      <div
        className="mt-3 flex gap-2 rounded-md border border-[#c9b8f2] bg-[#f6f0ff] px-3 py-2 text-sm text-[#4b2e8f]
                   dark:border-[#3d2e63] dark:bg-[#1a1330] dark:text-[#d9c8ff]"
      >
        <Sparkles size={16} className="mt-0.5 shrink-0" />
        <p>{repo.explanation}</p>
      </div>
    </article>
  );
}
