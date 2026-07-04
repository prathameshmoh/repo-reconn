import { SearchX } from "lucide-react";

export default function EmptyState({ title, message }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 rounded-md border border-dashed
                     border-border dark:border-border-dark py-16 text-center px-4">
      <SearchX size={28} className="text-fg-muted dark:text-fg-dark-muted" />
      <h3 className="font-semibold text-fg dark:text-fg-dark">{title}</h3>
      <p className="max-w-sm text-sm text-fg-muted dark:text-fg-dark-muted">{message}</p>
    </div>
  );
}
