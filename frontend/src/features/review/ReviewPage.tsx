import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, ExternalLink, RotateCcw, Timer, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../../api/client";
import { EmptyState, ErrorMessage, Loading } from "../../components/Feedback";
import type {
  Classification,
  DueCard,
  Evaluation,
  Rating,
  StudySession,
} from "../../types";

const ratingLabels: Array<{ rating: Rating; label: string; key: string }> = [
  { rating: "again", label: "Otra vez", key: "1" },
  { rating: "hard", label: "Difícil", key: "2" },
  { rating: "good", label: "Bien", key: "3" },
  { rating: "easy", label: "Fácil", key: "4" },
];

const classificationLabel: Record<Classification, string> = {
  correct: "Respuesta correcta",
  correct_fragile: "Acierto frágil",
  partial: "Respuesta parcial",
  incorrect: "Respuesta incorrecta",
  skipped: "Sin respuesta",
};

export function ReviewPage() {
  const queryClient = useQueryClient();
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState("");
  const [doubtful, setDoubtful] = useState(false);
  const [evaluation, setEvaluation] = useState<Evaluation | null>(null);
  const startedAt = useRef(performance.now());

  const due = useQuery({
    queryKey: ["due-cards"],
    queryFn: () => api<DueCard[]>("/reviews/due?limit=100"),
  });
  const session = useQuery({
    queryKey: ["daily-review-session"],
    queryFn: () =>
      api<StudySession>("/reviews/sessions", {
        method: "POST",
        body: JSON.stringify({
          session_type: "daily_review",
          configuration: { source: "due_cards" },
        }),
      }),
    staleTime: Number.POSITIVE_INFINITY,
  });
  const card = due.data?.[index];

  useEffect(() => {
    startedAt.current = performance.now();
  }, [index]);

  const evaluate = useMutation({
    mutationFn: (payload: { cardId: string; answer: string; doubtful: boolean }) =>
      api<Evaluation>(`/reviews/${payload.cardId}/answer`, {
        method: "POST",
        body: JSON.stringify({
          answer: payload.answer,
          doubtful: payload.doubtful,
          response_time_ms: Math.round(performance.now() - startedAt.current),
        }),
      }),
    onSuccess: setEvaluation,
  });

  const rate = useMutation({
    mutationFn: (rating: Rating) => {
      if (!card || !evaluation) throw new Error("No hay una respuesta evaluada.");
      return api(`/reviews/${card.id}/rate`, {
        method: "POST",
        body: JSON.stringify({
          rating,
          user_answer: answer,
          classification: evaluation.classification,
          response_time_ms: Math.round(performance.now() - startedAt.current),
          doubtful,
          late_recall: performance.now() - startedAt.current > 20_000,
          session_id: session.data?.id ?? null,
        }),
      });
    },
    onSuccess: () => {
      setAnswer("");
      setDoubtful(false);
      setEvaluation(null);
      setIndex((value) => value + 1);
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      void queryClient.invalidateQueries({ queryKey: ["due-cards"] });
      if (session.data && index + 1 >= (due.data?.length ?? 0)) {
        void api(`/reviews/sessions/${session.data.id}/finish`, { method: "POST" });
      }
    },
  });

  useEffect(() => {
    function keyboard(event: KeyboardEvent) {
      if (!evaluation || rate.isPending) return;
      const choice = ratingLabels.find((item) => item.key === event.key);
      if (choice) rate.mutate(choice.rating);
    }
    window.addEventListener("keydown", keyboard);
    return () => window.removeEventListener("keydown", keyboard);
  }, [evaluation, rate]);

  if (due.isLoading) return <Loading label="Preparando tarjetas vencidas…" />;
  if (due.error) return <ErrorMessage error={due.error} />;
  if (!card) {
    return (
      <div className="page review-page">
        <EmptyState title="Cola al día">
          No quedan tarjetas vencidas. Podés sumar el diagnóstico inicial desde{" "}
          <Link to="/datos">Datos y backups</Link> o crear conocimiento nuevo en la
          biblioteca.
        </EmptyState>
      </div>
    );
  }

  const progress = due.data?.length ? (index / due.data.length) * 100 : 0;

  return (
    <div className="page review-page">
      <header className="review-header">
        <div>
          <span className="eyebrow">Repaso diario</span>
          <strong>
            {index + 1} <span>/ {due.data?.length}</span>
          </strong>
        </div>
        <div className="review-progress" aria-label={`${Math.round(progress)}% completado`}>
          <span style={{ width: `${progress}%` }} />
        </div>
        <span className="timer-label">
          <Timer size={17} /> respuesta escrita
        </span>
      </header>

      <article className={`review-card ${evaluation ? "review-card--revealed" : ""}`}>
        <div className="review-card__meta">
          <span>{card.item.category.replaceAll("_", " ")}</span>
          <span>Dificultad {card.item.difficulty}</span>
        </div>
        <p className="review-card__question">{card.front}</p>

        {!evaluation ? (
          <form
            className="answer-form"
            onSubmit={(event) => {
              event.preventDefault();
              evaluate.mutate({ cardId: card.id, answer, doubtful });
            }}
          >
            <label>
              Tu respuesta
              <input
                autoFocus
                value={answer}
                onChange={(event) => setAnswer(event.target.value)}
                placeholder="Escribí lo que recuperás de memoria…"
              />
            </label>
            <div className="answer-form__footer">
              <label className="doubt-check">
                <input
                  type="checkbox"
                  checked={doubtful}
                  onChange={(event) => setDoubtful(event.target.checked)}
                />
                Dudé al responder
              </label>
              <button className="button button--primary" disabled={evaluate.isPending}>
                {evaluate.isPending ? "Evaluando…" : "Comprobar"}
              </button>
            </div>
            {evaluate.error && <ErrorMessage error={evaluate.error} />}
          </form>
        ) : (
          <div className="answer-result">
            <div
              className={`result-heading result-heading--${evaluation.classification}`}
              role="status"
            >
              {["correct", "correct_fragile"].includes(evaluation.classification) ? (
                <Check size={22} />
              ) : (
                <X size={22} />
              )}
              <div>
                <strong>{classificationLabel[evaluation.classification]}</strong>
                <span>{evaluation.reason}</span>
              </div>
            </div>
            <div className="answer-comparison">
              <div>
                <span>Tu respuesta</span>
                <p>{answer || "—"}</p>
              </div>
              <div>
                <span>Respuesta canónica</span>
                <p>{card.item.canonical_answer}</p>
              </div>
            </div>
            {card.item.explanation && (
              <div className="explanation">
                <span>Contexto</span>
                <p>{card.item.explanation}</p>
              </div>
            )}
            {!!card.item.sources.length && (
              <div className="review-sources">
                {card.item.sources.map((source) => (
                  <a href={source.url} target="_blank" rel="noreferrer" key={source.id}>
                    {source.provider}: {source.title} <ExternalLink size={13} />
                  </a>
                ))}
              </div>
            )}
          </div>
        )}
      </article>

      {evaluation && (
        <section className="rating-panel">
          <div>
            <span>¿Cómo se sintió la recuperación?</span>
            <small>La sugerencia actual es “{evaluation.suggested_rating}”.</small>
          </div>
          <div className="rating-buttons">
            {ratingLabels.map(({ rating, label, key }) => (
              <button
                key={rating}
                className={`rating-button rating-button--${rating}`}
                onClick={() => rate.mutate(rating)}
                disabled={rate.isPending}
              >
                <span>{key}</span>
                {rating === "again" && <RotateCcw size={16} />}
                {label}
              </button>
            ))}
          </div>
          {rate.error && <ErrorMessage error={rate.error} />}
        </section>
      )}
    </div>
  );
}
