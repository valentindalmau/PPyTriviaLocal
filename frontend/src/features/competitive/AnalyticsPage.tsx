import { useQuery } from "@tanstack/react-query";
import { Brain, Clock3, ShieldCheck, TriangleAlert } from "lucide-react";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type { CompetitiveAnalytics } from "../../types";

export function AnalyticsPage() {
  const analytics = useQuery({
    queryKey: ["competitive-analytics"],
    queryFn: () => api<CompetitiveAnalytics>("/competitive/analytics"),
  });
  if (analytics.isLoading) return <Loading label="Leyendo intentos competitivos…" />;
  if (analytics.error) return <ErrorMessage error={analytics.error} />;
  const data = analytics.data!;

  return (
    <div className="page">
      <header className="page-header">
        <span className="eyebrow">Calidad de recuperación</span>
        <h1>Analítica competitiva</h1>
        <p>
          El acierto bruto no alcanza: esta vista separa recuperación segura,
          familiaridad frágil y desconocimiento.
        </p>
      </header>
      <section className="analytics-hero">
        <article>
          <ShieldCheck size={21} />
          <span>Seguro</span>
          <strong>{data.secure_rate}%</strong>
          <div className="progress"><i style={{ width: `${data.secure_rate}%` }} /></div>
        </article>
        <article>
          <Brain size={21} />
          <span>Frágil o tardío</span>
          <strong>{data.fragile_rate}%</strong>
          <div className="progress"><i style={{ width: `${data.fragile_rate}%` }} /></div>
        </article>
        <article>
          <TriangleAlert size={21} />
          <span>Desconocido</span>
          <strong>{data.unknown_rate}%</strong>
          <div className="progress"><i style={{ width: `${data.unknown_rate}%` }} /></div>
        </article>
        <article>
          <Clock3 size={21} />
          <span>Tiempo medio</span>
          <strong>{(data.average_response_ms / 1000).toFixed(1)}s</strong>
          <small>{data.total_attempts} intentos</small>
        </article>
      </section>
      <section className="two-column analytics-columns">
        <article className="panel">
          <div className="panel__header">
            <div>
              <span className="eyebrow">Patrones</span>
              <h2>Confusiones frecuentes</h2>
            </div>
          </div>
          {data.frequent_confusions.length ? (
            <div className="confusion-list">
              {data.frequent_confusions.map((item, index) => (
                <div key={item.title}>
                  <span>{String(index + 1).padStart(2, "0")}</span>
                  <strong>{item.title}</strong>
                  <b>{item.count}</b>
                </div>
              ))}
            </div>
          ) : (
            <p className="panel__empty">
              Las confusiones aparecerán después de los primeros diagnósticos.
            </p>
          )}
        </article>
        <article className="panel panel--warm">
          <span className="eyebrow">Historial</span>
          <h2>{data.completed_sessions} sesiones completadas</h2>
          <p>
            Las respuestas de trivia, diagnóstico y rosco también actualizan FSRS,
            por lo que un error competitivo vuelve pronto al repaso diario.
          </p>
        </article>
      </section>
    </div>
  );
}
