import { AlertCircle, LoaderCircle } from "lucide-react";

export function Loading({ label = "Cargando…" }: { label?: string }) {
  return (
    <div className="feedback" role="status">
      <LoaderCircle className="spin" size={22} />
      <span>{label}</span>
    </div>
  );
}

export function ErrorMessage({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : "Ocurrió un error inesperado.";
  return (
    <div className="feedback feedback--error" role="alert">
      <AlertCircle size={22} />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="empty-state">
      <span className="empty-state__glyph">◎</span>
      <h2>{title}</h2>
      <p>{children}</p>
    </div>
  );
}

