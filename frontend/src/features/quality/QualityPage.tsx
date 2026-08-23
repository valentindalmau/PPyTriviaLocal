import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Brain,
  CheckCheck,
  GitCompareArrows,
  Layers3,
  RefreshCw,
  ScanSearch,
  ShieldAlert,
} from "lucide-react";
import { Link } from "react-router-dom";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type { DuplicatePair, QualityOverview, StudySettings } from "../../types";

const signalLabels: Record<string, string> = {
  external_id: "mismo ID externo",
  entity_id: "misma entidad",
  answer_category: "respuesta y categoría",
  prompt: "pregunta idéntica",
  text_similarity: "texto similar",
  embedding: "similitud semántica",
};

export function QualityPage() {
  const queryClient = useQueryClient();
  const overview = useQuery({
    queryKey: ["quality-overview"],
    queryFn: () => api<QualityOverview>("/quality/overview"),
  });
  const duplicates = useQuery({
    queryKey: ["quality-duplicates"],
    queryFn: () => api<DuplicatePair[]>("/quality/duplicates"),
  });
  const settings = useQuery({
    queryKey: ["settings"],
    queryFn: () => api<StudySettings>("/settings"),
  });
  const resolve = useMutation({
    mutationFn: ({
      pair,
      action,
    }: {
      pair: DuplicatePair;
      action: "keep_both" | "merged" | "discarded" | "contrast";
    }) =>
      api("/quality/duplicates/resolve", {
        method: "POST",
        body: JSON.stringify({
          primary_item_id: pair.first.id,
          secondary_item_id: pair.second.id,
          action,
        }),
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["quality-overview"] });
      void queryClient.invalidateQueries({ queryKey: ["quality-duplicates"] });
      void queryClient.invalidateQueries({ queryKey: ["items"] });
    },
  });
  const embeddings = useMutation({
    mutationFn: () =>
      api<{ embedded: number; cached: number }>("/quality/embeddings/refresh", {
        method: "POST",
        body: JSON.stringify({ limit: 500 }),
      }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["quality-duplicates"] }),
  });

  if (overview.isLoading) return <Loading />;
  if (overview.error) return <ErrorMessage error={overview.error} />;
  const data = overview.data;
  if (!data) return null;

  return (
    <div className="page quality-page">
      <header className="page-header page-header--split">
        <div>
          <span className="eyebrow">Fase 4 · adaptación</span>
          <h1>Calidad y memoria</h1>
          <p>
            Priorización por debilidad, vigencia factual y decisiones explícitas
            sobre duplicados.
          </p>
        </div>
        <button
          className="button button--secondary"
          disabled={embeddings.isPending || !settings.data?.ollama_embedding_model}
          onClick={() => embeddings.mutate()}
          title={
            settings.data?.ollama_embedding_model
              ? "Actualizar similitud semántica"
              : "Elegí un modelo de embeddings en Ajustes"
          }
        >
          <RefreshCw size={17} />{" "}
          {embeddings.isPending ? "Calculando…" : "Actualizar similitud"}
        </button>
      </header>

      {(resolve.error || embeddings.error) && (
        <ErrorMessage error={resolve.error ?? embeddings.error} />
      )}
      {embeddings.data && (
        <div className="notice">
          Embeddings: {embeddings.data.embedded} actualizados y{" "}
          {embeddings.data.cached} vigentes.
        </div>
      )}

      <section className="quality-metrics">
        <article>
          <Brain size={20} />
          <strong>{data.estimated_retention}%</strong>
          <span>retención estimada</span>
        </article>
        <article>
          <CheckCheck size={20} />
          <strong>{data.mastered_words}</strong>
          <span>palabras dominadas</span>
        </article>
        <article>
          <ShieldAlert size={20} />
          <strong>{data.forgotten_items}</strong>
          <span>conocimientos frágiles</span>
        </article>
        <article>
          <Layers3 size={20} />
          <strong>{data.relation_count}</strong>
          <span>relaciones explícitas</span>
        </article>
      </section>

      <div className="quality-grid">
        <section className="panel">
          <div className="panel__header">
            <div>
              <span className="eyebrow">Próxima acción</span>
              <h2>Recomendaciones adaptativas</h2>
            </div>
          </div>
          <div className="recommendation-list">
            {data.recommendations.map((item, index) => (
              <article key={`${item.kind}-${item.item_id ?? item.title}-${index}`}>
                <b>{item.priority}</b>
                <div>
                  <strong>{item.title}</strong>
                  <p>{item.reason}</p>
                </div>
                {item.item_id && (
                  <Link to={`/biblioteca?item=${item.item_id}`}>Revisar</Link>
                )}
              </article>
            ))}
            {!data.recommendations.length && (
              <p className="panel__empty">
                Todavía no hay suficiente historial para recomendar ajustes.
              </p>
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panel__header">
            <div>
              <span className="eyebrow">Por categoría</span>
              <h2>Recuperación segura débil</h2>
            </div>
          </div>
          <div className="quality-bars">
            {data.weak_categories.map((row) => (
              <div key={row.category}>
                <span>
                  <strong>{row.category.replaceAll("_", " ")}</strong>
                  <small>
                    {row.attempts} intentos · {row.secure_rate}% seguro
                  </small>
                </span>
                <i>
                  <b style={{ width: `${row.secure_rate}%` }} />
                </i>
              </div>
            ))}
            {!data.weak_categories.length && (
              <p className="panel__empty">No hay categorías débiles confirmadas.</p>
            )}
          </div>
        </section>
      </div>

      {!!data.stale_volatile.length && (
        <section className="panel volatile-panel">
          <div className="panel__header">
            <div>
              <span className="eyebrow">Seguridad factual</span>
              <h2>Contenido volátil vencido</h2>
            </div>
            <span className="status status--needs_review">
              {data.stale_volatile.length} fuera del entrenamiento
            </span>
          </div>
          <div className="volatile-list">
            {data.stale_volatile.map((item) => (
              <Link to={`/biblioteca?item=${item.id}`} key={item.id}>
                <strong>{item.title}</strong>
                <span>
                  Vigente al{" "}
                  {item.valid_as_of
                    ? new Date(item.valid_as_of).toLocaleDateString("es-AR")
                    : "sin fecha"}
                </span>
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="panel duplicate-panel">
        <div className="panel__header">
          <div>
            <span className="eyebrow">Deduplicación multicapa</span>
            <h2>Coincidencias por resolver</h2>
          </div>
          <strong>{duplicates.data?.length ?? data.duplicate_count}</strong>
        </div>
        {duplicates.isLoading && <Loading />}
        {duplicates.error && <ErrorMessage error={duplicates.error} />}
        <div className="duplicate-list">
          {duplicates.data?.map((pair) => (
            <article key={`${pair.first.id}-${pair.second.id}`}>
              <div className="duplicate-comparison">
                <div>
                  <span>Principal</span>
                  <strong>{pair.first.title}</strong>
                  <p>{pair.first.prompt}</p>
                  <b>{pair.first.canonical_answer}</b>
                </div>
                <GitCompareArrows size={22} />
                <div>
                  <span>Segundo</span>
                  <strong>{pair.second.title}</strong>
                  <p>{pair.second.prompt}</p>
                  <b>{pair.second.canonical_answer}</b>
                </div>
              </div>
              <div className="chip-row">
                {pair.signals.map((signal) => (
                  <span className="chip" key={signal.reason}>
                    {signalLabels[signal.reason] ?? signal.reason} ·{" "}
                    {Math.round(signal.score * 100)}%
                  </span>
                ))}
              </div>
              <footer className="button-row">
                <button
                  className="button button--primary"
                  disabled={resolve.isPending}
                  onClick={() => resolve.mutate({ pair, action: "merged" })}
                >
                  Fusionar
                </button>
                <button
                  className="button button--secondary"
                  disabled={resolve.isPending}
                  onClick={() => resolve.mutate({ pair, action: "contrast" })}
                >
                  Crear contraste
                </button>
                <button
                  className="button button--ghost"
                  disabled={resolve.isPending}
                  onClick={() => resolve.mutate({ pair, action: "keep_both" })}
                >
                  Conservar ambos
                </button>
                <button
                  className="button button--ghost"
                  disabled={resolve.isPending}
                  onClick={() => resolve.mutate({ pair, action: "discarded" })}
                >
                  Descartar segundo
                </button>
              </footer>
            </article>
          ))}
          {!duplicates.isLoading && !duplicates.data?.length && (
            <div className="quality-empty">
              <ScanSearch size={28} />
              <strong>No hay duplicados pendientes</strong>
              <span>Las decisiones anteriores quedan registradas.</span>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
