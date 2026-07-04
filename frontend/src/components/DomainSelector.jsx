export default function DomainSelector({ domains, selected, onSelect }) {
  return (
    <div className="border-b border-border dark:border-border-dark">
      <nav
        className="flex flex-wrap gap-1 overflow-x-auto px-1 pb-px"
        aria-label="Project domain"
      >
        {domains.map((d) => {
          const isActive = d.id === selected;
          return (
            <button
              key={d.id}
              onClick={() => onSelect(d.id)}
              aria-pressed={isActive}
              className={[
                "whitespace-nowrap rounded-t-md border border-b-0 px-3 py-2 text-sm font-medium transition-colors",
                isActive
                  ? "border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark text-fg dark:text-fg-dark -mb-px"
                  : "border-transparent text-fg-muted dark:text-fg-dark-muted hover:text-fg dark:hover:text-fg-dark hover:bg-canvas-subtle dark:hover:bg-canvas-dark-subtle",
              ].join(" ")}
            >
              {d.label}
            </button>
          );
        })}
      </nav>
    </div>
  );
}
