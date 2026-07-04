import { useEffect, useState, useCallback } from "react";
import { Github } from "lucide-react";
import ThemeToggle from "../components/ThemeToggle";
import DomainSelector from "../components/DomainSelector";
import SearchBar from "../components/SearchBar";
import FilterPanel from "../components/FilterPanel";
import RepoList from "../components/RepoList";
import { fetchDomains, searchRepositories } from "../api/client";

const FALLBACK_DOMAINS = [
  { id: "ai", label: "AI" },
  { id: "machine-learning", label: "Machine Learning" },
  { id: "web-development", label: "Web Development" },
  { id: "mobile-development", label: "Mobile Development" },
  { id: "cybersecurity", label: "Cybersecurity" },
  { id: "data-engineering", label: "Data Engineering" },
  { id: "devops-cloud", label: "DevOps & Cloud" },
  { id: "game-development", label: "Game Development" },
  { id: "blockchain", label: "Blockchain" },
  { id: "embedded-iot", label: "Embedded & IoT" },
];

const DEFAULT_FILTERS = {
  language: null,
  min_stars: null,
  max_stars: null,
  license: null,
  updated_within_days: null,
  sort_by: "relevance",
};

export default function Home() {
  const [domains, setDomains] = useState(FALLBACK_DOMAINS);
  const [selectedDomain, setSelectedDomain] = useState(FALLBACK_DOMAINS[0].id);
  const [description, setDescription] = useState("");
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [allResults, setAllResults] = useState([]); // full ranked set from last search
  const [loading, setLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [error, setError] = useState(null);
  const [warnings, setWarnings] = useState([]);
  const [resultMeta, setResultMeta] = useState({ isLowConfidence: false, message: null, suggestions: [] });

  useEffect(() => {
    fetchDomains()
      .then((data) => {
        if (Array.isArray(data) && data.length > 0) {
          setDomains(data.map((d) => ({ id: d.id, label: d.label })));
        }
      })
      .catch(() => {
        // Backend may be unreachable; fall back to the static domain list silently.
      });
  }, []);

  const runSearch = useCallback(async () => {
    if (description.trim().length < 3) return;
    setLoading(true);
    setError(null);
    try {
      const response = await searchRepositories({
        domain: selectedDomain,
        description,
        filters,
      });
      setAllResults(response.results);
      setWarnings(response.warnings || []);
      setResultMeta({
        isLowConfidence: response.is_low_confidence || false,
        message: response.message || null,
        suggestions: response.suggestions || [],
      });
      setHasSearched(true);
    } catch (err) {
      setError(err.message || "Something went wrong while searching.");
      setAllResults([]);
      setHasSearched(true);
    } finally {
      setLoading(false);
    }
  }, [description, selectedDomain, filters]);

  // Re-run filters/sort locally against the last fetched result set, without
  // re-hitting GitHub, whenever filters change after a search has happened.
  const handleFiltersChange = useCallback(
    (nextFilters) => {
      setFilters(nextFilters);
      if (hasSearched && description.trim().length >= 3) {
        // Re-run through the backend's filter/sort logic (fast, cached candidates
        // aren't re-fetched from GitHub thanks to the TTL cache), keeping a single
        // source of truth for filter/sort behavior between client and server.
        searchRepositories({ domain: selectedDomain, description, filters: nextFilters })
          .then((response) => {
            setAllResults(response.results);
            setWarnings(response.warnings || []);
            setResultMeta({
              isLowConfidence: response.is_low_confidence || false,
              message: response.message || null,
              suggestions: response.suggestions || [],
            });
          })
          .catch((err) => setError(err.message || "Something went wrong while filtering."));
      }
    },
    [hasSearched, description, selectedDomain]
  );

  return (
    <div className="min-h-screen bg-canvas dark:bg-canvas-dark">
      <header className="border-b border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark">
        <div className="mx-auto flex max-w-6xl items-center gap-4 px-4 py-3">
          <div className="flex items-center gap-2 text-fg dark:text-fg-dark">
            <Github size={28} />
            <span className="hidden text-base font-semibold sm:inline">Repo Recommender</span>
          </div>
          <div className="flex-1">
            <SearchBar value={description} onChange={setDescription} onSubmit={runSearch} loading={loading} />
          </div>
          <ThemeToggle />
        </div>
        <div className="mx-auto max-w-6xl px-4">
          <DomainSelector domains={domains} selected={selectedDomain} onSelect={setSelectedDomain} />
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">
        {error && (
          <div className="mb-4 rounded-md border border-[#f8b4a8] bg-[#ffebe9] px-3 py-2 text-sm text-[#82071e]
                           dark:border-[#6e2a24] dark:bg-[#3b0d0d] dark:text-[#ffa198]">
            {error}
          </div>
        )}
        {warnings.length > 0 && (
          <div className="mb-4 space-y-1">
            {warnings.map((w, i) => (
              <div
                key={i}
                className="rounded-md border border-[#f0d68a] bg-[#fff8c5] px-3 py-2 text-sm text-[#6e5300]
                           dark:border-[#5c4a12] dark:bg-[#3b2f0c] dark:text-[#e3b341]"
              >
                {w}
              </div>
            ))}
          </div>
        )}

        <div className="flex flex-col gap-6 md:flex-row">
          <FilterPanel filters={filters} onChange={handleFiltersChange} />
          <div className="flex-1">
            <RepoList results={allResults} loading={loading} hasSearched={hasSearched} resultMeta={resultMeta} />
          </div>
        </div>
      </main>
    </div>
  );
}
