const SORT_OPTIONS = [
  { value: "relevance", label: "Best match" },
  { value: "stars", label: "Most stars" },
  { value: "recently-updated", label: "Recently updated" },
  { value: "health", label: "Repo health" },
];

const COMMON_LANGUAGES = [
  "Python",
  "TypeScript",
  "JavaScript",
  "Go",
  "Rust",
  "Java",
  "C++",
  "C#",
  "Ruby",
  "PHP",
  "Swift",
  "Kotlin",
];

const COMMON_LICENSES = [
  "MIT License",
  "Apache License 2.0",
  "GNU General Public License v3.0",
  "BSD 3-Clause \"New\" or \"Revised\" License",
  "The Unlicense",
];

function SidebarSection({ title, children }) {
  return (
    <div className="border-b border-border dark:border-border-dark py-4 first:pt-0 last:border-b-0">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-fg-muted dark:text-fg-dark-muted">
        {title}
      </h3>
      {children}
    </div>
  );
}

export default function FilterPanel({ filters, onChange }) {
  const update = (patch) => onChange({ ...filters, ...patch });

  return (
    <aside className="w-full shrink-0 md:w-56">
      <SidebarSection title="Sort">
        <div className="space-y-1.5">
          {SORT_OPTIONS.map((opt) => (
            <label key={opt.value} className="flex items-center gap-2 text-sm cursor-pointer">
              <input
                type="radio"
                name="sort_by"
                checked={filters.sort_by === opt.value}
                onChange={() => update({ sort_by: opt.value })}
                className="accent-link dark:accent-link-dark"
              />
              <span className="text-fg dark:text-fg-dark">{opt.label}</span>
            </label>
          ))}
        </div>
      </SidebarSection>

      <SidebarSection title="Language">
        <select
          value={filters.language || ""}
          onChange={(e) => update({ language: e.target.value || null })}
          className="w-full rounded-md border border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark
                     px-2 py-1.5 text-sm text-fg dark:text-fg-dark"
        >
          <option value="">Any language</option>
          {COMMON_LANGUAGES.map((lang) => (
            <option key={lang} value={lang}>
              {lang}
            </option>
          ))}
        </select>
      </SidebarSection>

      <SidebarSection title="Stars">
        <div className="flex items-center gap-2">
          <input
            type="number"
            min="0"
            placeholder="Min"
            value={filters.min_stars ?? ""}
            onChange={(e) => update({ min_stars: e.target.value ? Number(e.target.value) : null })}
            className="w-1/2 rounded-md border border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark
                       px-2 py-1.5 text-sm text-fg dark:text-fg-dark"
          />
          <span className="text-fg-muted dark:text-fg-dark-muted">–</span>
          <input
            type="number"
            min="0"
            placeholder="Max"
            value={filters.max_stars ?? ""}
            onChange={(e) => update({ max_stars: e.target.value ? Number(e.target.value) : null })}
            className="w-1/2 rounded-md border border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark
                       px-2 py-1.5 text-sm text-fg dark:text-fg-dark"
          />
        </div>
      </SidebarSection>

      <SidebarSection title="License">
        <select
          value={filters.license || ""}
          onChange={(e) => update({ license: e.target.value || null })}
          className="w-full rounded-md border border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark
                     px-2 py-1.5 text-sm text-fg dark:text-fg-dark"
        >
          <option value="">Any license</option>
          {COMMON_LICENSES.map((lic) => (
            <option key={lic} value={lic}>
              {lic}
            </option>
          ))}
        </select>
      </SidebarSection>

      <SidebarSection title="Last updated">
        <select
          value={filters.updated_within_days ?? ""}
          onChange={(e) =>
            update({ updated_within_days: e.target.value ? Number(e.target.value) : null })
          }
          className="w-full rounded-md border border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark
                     px-2 py-1.5 text-sm text-fg dark:text-fg-dark"
        >
          <option value="">Any time</option>
          <option value="7">Past week</option>
          <option value="30">Past month</option>
          <option value="180">Past 6 months</option>
          <option value="365">Past year</option>
        </select>
      </SidebarSection>
    </aside>
  );
}
