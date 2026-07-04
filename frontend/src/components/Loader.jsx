export default function Loader() {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-fg-muted dark:text-fg-dark-muted">
      <div
        className="h-8 w-8 animate-spin rounded-full border-2 border-border dark:border-border-dark border-t-link dark:border-t-link-dark motion-reduce:animate-none"
        aria-hidden="true"
      />
      <p className="text-sm">Searching GitHub and ranking matches…</p>
    </div>
  );
}
