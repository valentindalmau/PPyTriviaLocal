import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CirclePause,
  CirclePlay,
  ExternalLink,
  FastForward,
  Timer,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { api } from "../../api/client";
import { ErrorMessage } from "../../components/Feedback";
import type {
  CompetitiveAnswerResult,
  CompetitiveMode,
  CompetitiveState,
} from "../../types";
import {
  CompetitiveSetup,
  type CompetitiveSetupPayload,
} from "./CompetitiveSetup";
import { ReportPanel } from "./ReportPanel";

const outcomeLabels = {
  secure: "Conocimiento seguro",
  fragile: "Recuperación frágil",
  late_recall: "Recuperación tardía",
  confusion: "Confusión",
  recognition_without_recall: "Reconocimiento sin recuperación",
  total_unknown: "Desconocimiento total",
};

function formatTime(milliseconds: number | null) {
  if (milliseconds === null) return "sin límite";
  const seconds = Math.max(0, Math.ceil(milliseconds / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

export function KnowledgeGame({
  mode,
  title,
  description,
}: {
  mode: "trivia" | "diagnostic" | "rosco";
  title: string;
  description: string;
}) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<CompetitiveState | null>(null);
  const [result, setResult] = useState<CompetitiveAnswerResult | null>(null);
  const [answer, setAnswer] = useState("");
  const [confidence, setConfidence] = useState(3);
  const [doubtful, setDoubtful] = useState(false);
  const [recognitionOnly, setRecognitionOnly] = useState(false);
  const [clock, setClock] = useState<number | null>(null);
  const startedAt = useRef(performance.now());

  const resumable = useQuery({
    queryKey: ["competitive-sessions", mode],
    queryFn: () =>
      api<CompetitiveState[]>(
        `/competitive/sessions?mode=${mode}&status=paused&limit=5`,
      ),
    enabled: mode === "diagnostic" && state === null,
  });

  useEffect(() => {
    setClock(state?.remaining_ms ?? null);
    if (!state || state.status !== "active" || state.remaining_ms === null) return;
    const interval = window.setInterval(
      () => setClock((value) => (value === null ? null : Math.max(0, value - 250))),
      250,
    );
    return () => window.clearInterval(interval);
  }, [state]);

  const create = useMutation({
    mutationFn: (payload: CompetitiveSetupPayload) =>
      api<CompetitiveState>("/competitive/sessions", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (next) => {
      setState(next);
      startedAt.current = performance.now();
    },
  });
  const submitAnswer = useMutation({
    mutationFn: () => {
      if (!state) throw new Error("No hay sesión activa.");
      return api<CompetitiveAnswerResult>(
        `/competitive/sessions/${state.id}/answer`,
        {
          method: "POST",
          body: JSON.stringify({
            answer,
            confidence,
            doubtful,
            recognition_only: recognitionOnly,
            response_time_ms: Math.round(performance.now() - startedAt.current),
          }),
        },
      );
    },
    onSuccess: setResult,
  });
  const control = useMutation({
    mutationFn: ({
      action,
      sessionId,
    }: {
      action: "pause" | "resume";
      sessionId?: string;
    }) => {
      const targetId = sessionId ?? state?.id;
      if (!targetId) throw new Error("No hay sesión.");
      return api<CompetitiveState>(
        `/competitive/sessions/${targetId}/${action}`,
        { method: "POST" },
      );
    },
    onSuccess: (next) => {
      setState(next);
      void queryClient.invalidateQueries({
        queryKey: ["competitive-sessions", mode],
      });
    },
  });
  const pass = useMutation({
    mutationFn: () => {
      if (!state) throw new Error("No hay rosco activo.");
      return api<CompetitiveState>(
        `/competitive/sessions/${state.id}/pass`,
        {
          method: "POST",
          body: JSON.stringify({
            response_time_ms: Math.round(performance.now() - startedAt.current),
          }),
        },
      );
    },
    onSuccess: (next) => {
      setState(next);
      resetQuestion();
    },
  });

  function resetQuestion() {
    setResult(null);
    setAnswer("");
    setDoubtful(false);
    setRecognitionOnly(false);
    setConfidence(3);
    startedAt.current = performance.now();
  }

  function continueGame() {
    if (!result) return;
    setState(result.next_state);
    resetQuestion();
    void queryClient.invalidateQueries({ queryKey: ["competitive-analytics"] });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    submitAnswer.mutate();
  }

  if (!state) {
    return (
      <div className="page">
        <header className="page-header">
          <span className="eyebrow">Entrenamiento competitivo</span>
          <h1>{title}</h1>
          <p>{description}</p>
        </header>
        {mode === "diagnostic" && !!resumable.data?.length && (
          <section className="resume-panel">
            <span className="eyebrow">Sesiones pausadas</span>
            {resumable.data.map((session) => (
              <button
                key={session.id}
                onClick={() => {
                  setState(session);
                  control.mutate({ action: "resume", sessionId: session.id });
                }}
              >
                <span>
                  Diagnóstico · {session.current_index}/{session.total}
                </span>
                <CirclePlay size={17} /> Reanudar
              </button>
            ))}
          </section>
        )}
        {create.error && <ErrorMessage error={create.error} />}
        <CompetitiveSetup
          mode={mode as CompetitiveMode}
          busy={create.isPending}
          onStart={(payload) => create.mutate(payload)}
        />
      </div>
    );
  }

  if (state.status === "completed" || state.status === "expired") {
    return (
      <div className="page competitive-page">
        <ReportPanel
          sessionId={state.id}
          onRestart={() => {
            setState(null);
            resetQuestion();
          }}
        />
      </div>
    );
  }

  const question = state.question;
  if (!question) return null;

  return (
    <div className={`page competitive-page competitive-page--${mode}`}>
      <header className="game-topbar">
        <div>
          <span className="eyebrow">{title}</span>
          <strong>
            {question.position}/{question.total}
          </strong>
        </div>
        <div className="review-progress">
          <span style={{ width: `${(question.position / question.total) * 100}%` }} />
        </div>
        <div className="game-clock">
          <Timer size={17} />
          <strong>{formatTime(clock)}</strong>
        </div>
        {mode === "diagnostic" && (
          <button
            className="button button--ghost"
            onClick={() =>
              control.mutate({
                action: state.status === "paused" ? "resume" : "pause",
              })
            }
          >
            {state.status === "paused" ? <CirclePlay size={16} /> : <CirclePause size={16} />}
            {state.status === "paused" ? "Reanudar" : "Pausar"}
          </button>
        )}
      </header>

      {state.status === "paused" ? (
        <section className="paused-state">
          <CirclePause size={42} />
          <h2>Diagnóstico pausado</h2>
          <p>La pregunta y tu posición quedaron guardadas localmente.</p>
          <button
            className="button button--primary"
            onClick={() => control.mutate({ action: "resume" })}
          >
            <CirclePlay size={17} /> Continuar
          </button>
        </section>
      ) : (
        <article className="game-card">
          <div className="game-card__meta">
            <span>{question.category.replaceAll("_", " ")}</span>
            <span>Dificultad {question.difficulty}</span>
            <span>{state.score} pts</span>
          </div>
          {mode === "rosco" && (
            <div className="rosco-focus">
              <span>{question.letter}</span>
              <p>
                {question.letter_rule === "starts_with" ? "Empieza con" : "Contiene"}{" "}
                <strong>{question.letter}</strong> · Vuelta {state.round_number}
              </p>
            </div>
          )}
          <h2>{question.prompt}</h2>

          {!result ? (
            <form className="game-answer" onSubmit={submit}>
              <label>
                Tu respuesta
                <input
                  autoFocus
                  value={answer}
                  onChange={(event) => setAnswer(event.target.value)}
                  placeholder="Sin opciones: recuperá y escribí"
                />
              </label>
              <div className="confidence-field">
                <span>Confianza</span>
                {[1, 2, 3, 4, 5].map((value) => (
                  <button
                    type="button"
                    className={confidence === value ? "active" : ""}
                    onClick={() => setConfidence(value)}
                    key={value}
                    aria-label={`Confianza ${value}`}
                  >
                    {value}
                  </button>
                ))}
              </div>
              <div className="game-flags">
                <label>
                  <input
                    type="checkbox"
                    checked={doubtful}
                    onChange={(event) => setDoubtful(event.target.checked)}
                  />
                  Dudé
                </label>
                <label>
                  <input
                    type="checkbox"
                    checked={recognitionOnly}
                    onChange={(event) => setRecognitionOnly(event.target.checked)}
                  />
                  Lo reconocí, pero no lo recuperé
                </label>
              </div>
              <div className="game-actions">
                {mode === "rosco" && (
                  <button
                    type="button"
                    className="button button--secondary"
                    onClick={() => pass.mutate()}
                  >
                    <FastForward size={16} /> Pasapalabra
                  </button>
                )}
                <button
                  className="button button--primary"
                  disabled={submitAnswer.isPending}
                >
                  Comprobar
                </button>
              </div>
              {(submitAnswer.error || pass.error) && (
                <ErrorMessage error={submitAnswer.error ?? pass.error} />
              )}
            </form>
          ) : (
            <div className="game-result">
              <span className={`outcome outcome--${result.cognitive_outcome}`}>
                {outcomeLabels[result.cognitive_outcome]}
              </span>
              <h3>{result.reason}</h3>
              <div className="canonical-reveal">
                <span>Respuesta canónica</span>
                <strong>{String(result.canonical_answer)}</strong>
              </div>
              <p>{result.explanation}</p>
              {!!result.sources.length && (
                <div className="review-sources">
                  {result.sources.map((source) => (
                    <a href={source.url} target="_blank" rel="noreferrer" key={source.url}>
                      {source.provider}: {source.title} <ExternalLink size={13} />
                    </a>
                  ))}
                </div>
              )}
              <footer>
                <strong>+{result.score_delta} pts</strong>
                <button className="button button--primary" onClick={continueGame}>
                  {result.next_state.status === "completed" ? "Ver informe" : "Siguiente"}
                </button>
              </footer>
            </div>
          )}
        </article>
      )}
    </div>
  );
}
