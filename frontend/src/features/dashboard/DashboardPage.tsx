import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BookCheck, Clock3, Layers3, Target } from "lucide-react";
import { Link } from "react-router-dom";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type { Dashboard } from "../../types";

const number = new Intl.NumberFormat("es-AR");

export function DashboardPage() {
  const dashboard = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => api<Dashboard>("/dashboard"),
  });

  if (dashboard.isLoading) return <Loading label="Leyendo tu memoria local…" />;
  if (dashboard.error) return <ErrorMessage error={dashboard.error} />;
  const data = dashboard.data!;

  return (
    <div className="page">
      <header className="page-header page-header--split">
        <div>
          <span className="eyebrow">Panel de memoria</span>
          <h1>Lo importante vuelve hoy.</h1>
          <p>Una vista honesta de lo que sabés, lo que dudás y lo que toca recuperar.</p>
        </div>
        <span className="local-badge">
          <span className="status-dot" />
          SQLite local
        </span>
      </header>

      <section className="hero-study">
        <div>
          <span className="hero-study__label">Cola de hoy</span>
          <strong>{number.format(data.due_cards)}</strong>
          <span>{data.due_cards === 1 ? "tarjeta vencida" : "tarjetas vencidas"}</span>
        </div>
        <Link className="button button--light" to="/repaso">
          Empezar repaso <ArrowRight size={18} />
        </Link>
      </section>

      <section className="metric-grid" aria-label="Resumen">
        <article className="metric-card">
          <Layers3 size={19} />
          <span>Biblioteca</span>
          <strong>{number.format(data.total_items)}</strong>
          <small>{number.format(data.verified_items)} verificados</small>
        </article>
        <article className="metric-card">
          <BookCheck size={19} />
          <span>Repasadas hoy</span>
          <strong>{number.format(data.reviewed_today)}</strong>
          <small>{number.format(data.new_cards)} nuevas activas</small>
        </article>
        <article className="metric-card">
          <Target size={19} />
          <span>Acierto seguro</span>
          <strong>{data.safe_accuracy_30d}%</strong>
          <small>{data.accuracy_30d}% acierto bruto</small>
        </article>
        <article className="metric-card">
          <Clock3 size={19} />
          <span>Tiempo medio</span>
          <strong>
            {data.average_response_ms_30d
              ? `${(data.average_response_ms_30d / 1000).toFixed(1)}s`
              : "—"}
          </strong>
          <small>últimos 30 días</small>
        </article>
      </section>

      <section className="two-column">
        <article className="panel">
          <div className="panel__header">
            <div>
              <span className="eyebrow">Rendimiento</span>
              <h2>Por categoría</h2>
            </div>
            <span className="muted">30 días</span>
          </div>
          {data.category_performance.length ? (
            <div className="performance-list">
              {data.category_performance.map((category) => (
                <div className="performance-row" key={category.category}>
                  <div>
                    <strong>{category.category.replaceAll("_", " ")}</strong>
                    <span>{category.attempts} intentos</span>
                  </div>
                  <div className="progress">
                    <span style={{ width: `${category.accuracy}%` }} />
                  </div>
                  <b>{category.accuracy}%</b>
                </div>
              ))}
            </div>
          ) : (
            <p className="panel__empty">
              Todavía no hay repasos. Tu rendimiento aparecerá después de la primera sesión.
            </p>
          )}
        </article>

        <article className="panel panel--warm">
          <span className="eyebrow">Lectura útil</span>
          <h2>Calidad antes que volumen.</h2>
          <p>
            Tenés {data.partial_30d} respuestas parciales recientes. Los aciertos dudosos
            avanzan más despacio para que una sensación de familiaridad no se confunda con
            recuperación real.
          </p>
          <Link className="text-link" to="/biblioteca">
            Revisar biblioteca <ArrowRight size={16} />
          </Link>
        </article>
      </section>
    </div>
  );
}

