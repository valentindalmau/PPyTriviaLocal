import { useQuery } from "@tanstack/react-query";
import { Brain, Clock3, ShieldCheck, TriangleAlert } from "lucide-react";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type { CompetitiveReport } from "../../types";

export function ReportPanel({
  sessionId,
  onRestart,
}: {
  sessionId: string;
  onRestart: () => void;
}) {
  const report = useQuery({
    queryKey: ["competitive-report", sessionId],
    queryFn: () =>
      api<CompetitiveReport>(`/competitive/sessions/${sessionId}/report`),
  });
  if (report.isLoading) return <Loading label="Construyendo el informe…" />;
  if (report.error) return <ErrorMessage error={report.error} />;
  const data = report.data!;

  return (
    <section className="game-report">
      <header>
        <span className="eyebrow">Sesión completada</span>
        <h2>{data.session.score} puntos</h2>
        <p>
          {data.attempts} intentos · {data.session.correct_count} correctos ·{" "}
          {data.session.partial_count} parciales
        </p>
      </header>
      <div className="report-metrics">
        <article>
          <ShieldCheck size={19} />
          <strong>{data.secure}</strong>
          <span>Recuperación segura</span>
        </article>
        <article>
          <Brain size={19} />
          <strong>{data.fragile + data.late_recall}</strong>
          <span>Frágil o tardía</span>
        </article>
        <article>
          <TriangleAlert size={19} />
          <strong>{data.confusion + data.total_unknown}</strong>
          <span>Confusión o desconocido</span>
        </article>
        <article>
          <Clock3 size={19} />
          <strong>{(data.average_response_ms / 1000).toFixed(1)}s</strong>
          <span>Respuesta media</span>
        </article>
      </div>
      {!!data.categories.length && (
        <div className="report-categories">
          {data.categories.map((category) => (
            <div key={category.category}>
              <span>{category.category.replaceAll("_", " ")}</span>
              <div className="progress">
                <i style={{ width: `${category.accuracy}%` }} />
              </div>
              <strong>{category.accuracy}%</strong>
            </div>
          ))}
        </div>
      )}
      <button className="button button--secondary" onClick={onRestart}>
        Configurar otra sesión
      </button>
    </section>
  );
}

