import { Search } from "lucide-react";

export default function SearchBar({ value, onChange, onSubmit, loading }) {
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit();
      }}
      className="flex gap-2"
    >
      <div className="relative flex-1">
        <Search
          size={16}
          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-fg-muted dark:text-fg-dark-muted"
        />
        <input
          type="text"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder="Describe the project you want to build, e.g. 'a real-time chat app with end-to-end encryption'"
          className="w-full rounded-md border border-border dark:border-border-dark bg-canvas dark:bg-canvas-dark
                     py-2 pl-9 pr-3 text-sm text-fg dark:text-fg-dark placeholder:text-fg-muted dark:placeholder:text-fg-dark-muted
                     focus:border-link dark:focus:border-link-dark outline-none"
        />
      </div>
      <button
        type="submit"
        disabled={loading || value.trim().length < 3}
        className="rounded-md bg-positive dark:bg-positive-dark px-4 py-2 text-sm font-semibold text-white
                   disabled:opacity-50 disabled:cursor-not-allowed hover:opacity-90 transition-opacity"
      >
        {loading ? "Searching…" : "Find repos"}
      </button>
    </form>
  );
}
