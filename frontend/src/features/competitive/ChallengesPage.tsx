import { useMutation } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  GitCompareArrows,
  Link2,
  ListOrdered,
  Play,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { api } from "../../api/client";
import { ErrorMessage } from "../../components/Feedback";
import type {
  ChallengeOption,
  CompetitiveAnswerResult,
  CompetitiveMode,
  CompetitiveState,
} from "../../types";
import { ReportPanel } from "./ReportPanel";

const challengeModes: Array<{
  mode: "contrast" | "chronology" | "association";
  title: string;
  description: string;
  icon: typeof GitCompareArrows;
}> = [
  {
    mode: "contrast",
    title: "Contrastes",
    description: "Separá conceptos o palabras parecidas mediante casos mínimos.",
    icon: GitCompareArrows,
  },
  {
    mode: "chronology",
    title: "Cronologías",
    description: "Ordená acontecimientos y detectá huecos en tu línea temporal.",
    icon: ListOrdered,
  },
  {
    mode: "association",
    title: "Asociaciones",
    description: "Relacioná autores, obras, herramientas y funciones.",
    icon: Link2,
  },
];

export function ChallengesPage() {
  const [mode, setMode] = useState<
    "contrast" | "chronology" | "association"
  >("contrast");
  const [state, setState] = useState<CompetitiveState | null>(null);
  const [result, setResult] = useState<CompetitiveAnswerResult | null>(null);
  const [order, setOrder] = useState<ChallengeOption[]>([]);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [draggedIndex, setDraggedIndex] = useState<number | null>(null);
  const startedAt = useRef(performance.now());

  const create = useMutation({
    mutationFn: (selectedMode: CompetitiveMode) =>
      api<CompetitiveState>("/competitive/sessions", {
        method: "POST",
        body: JSON.stringify({ mode: selectedMode, count: 10 }),
      }),
    onSuccess: (next) => {
      setState(next);
      startedAt.current = performance.now();
    },
  });
  const answer = useMutation({
    mutationFn: (payload: string[] | Record<string, string>) => {
      if (!state) throw new Error("No hay reto activo.");
      return api<CompetitiveAnswerResult>(
        `/competitive/sessions/${state.id}/answer`,
        {
          method: "POST",
          body: JSON.stringify({
            answer: payload,
            confidence: 3,
            response_time_ms: Math.round(performance.now() - startedAt.current),
          }),
        },
      );
    },
    onSuccess: setResult,
  });

  const question = state?.question;
  useEffect(() => {
    if (!question?.payload) return;
    setOrder(question.payload.items ?? []);
    setMapping({});
    startedAt.current = performance.now();
  }, [question?.key, question?.payload]);

  function move(index: number, direction: -1 | 1) {
    const target = index + direction;
    if (target < 0 || target >= order.length) return;
    setOrder((current) => {
      const copy = [...current];
      const selected = copy[index];
      const other = copy[target];
      if (!selected || !other) return current;
      copy[index] = other;
      copy[target] = selected;
      return copy;
    });
  }

  function moveTo(from: number, to: number) {
    if (from === to || from < 0 || to < 0) return;
    setOrder((current) => {
      const copy = [...current];
      const [selected] = copy.splice(from, 1);
      if (!selected) return current;
      copy.splice(to, 0, selected);
      return copy;
    });
  }

  if (!state) {
    return (
      <div className="page">
        <header className="page-header">
          <span className="eyebrow">Recuperación relacional</span>
          <h1>Desafíos</h1>
          <p>
            No alcanza con reconocer hechos aislados: ordenalos, vinculalos y
            separalos de sus vecinos confundibles.
          </p>
        </header>
        <section className="challenge-picker">
          {challengeModes.map(({ mode: itemMode, title, description, icon: Icon }) => (
            <button
              className={mode === itemMode ? "active" : ""}
              onClick={() => setMode(itemMode)}
              key={itemMode}
            >
              <Icon size={22} />
              <strong>{title}</strong>
              <span>{description}</span>
            </button>
          ))}
        </section>
        {create.error && <ErrorMessage error={create.error} />}
        <button
          className="button button--primary challenge-start"
          onClick={() => create.mutate(mode)}
          disabled={create.isPending}
        >
          <Play size={17} /> {create.isPending ? "Preparando…" : "Comenzar desafíos"}
        </button>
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
            setResult(null);
          }}
        />
      </div>
    );
  }
  if (!question) return null;
  const left = question.payload?.left ?? [];
  const right = question.payload?.right ?? [];

  return (
    <div className="page competitive-page">
      <header className="game-topbar">
        <div>
          <span className="eyebrow">{question.title}</span>
          <strong>
            {question.position}/{question.total}
          </strong>
        </div>
        <div className="review-progress">
          <span style={{ width: `${(question.position / question.total) * 100}%` }} />
        </div>
        <span className="challenge-mode-label">{mode}</span>
      </header>
      <article className="game-card challenge-card">
        <div className="game-card__meta">
          <span>{question.category.replaceAll("_", " ")}</span>
          <span>Dificultad {question.difficulty}</span>
          <span>{state.score} pts</span>
        </div>
        <h2>{question.prompt}</h2>

        {!result && mode === "chronology" && (
          <div className="chronology-list">
            {order.map((item, index) => (
              <div
                draggable
                key={item.id}
                onDragStart={() => setDraggedIndex(index)}
                onDragOver={(event) => event.preventDefault()}
                onDrop={() => {
                  if (draggedIndex !== null) moveTo(draggedIndex, index);
                  setDraggedIndex(null);
                }}
                onDragEnd={() => setDraggedIndex(null)}
              >
                <span>{index + 1}</span>
                <strong>{item.label}</strong>
                <div>
                  <button
                    aria-label={`Subir ${item.label}`}
                    onClick={() => move(index, -1)}
                    disabled={index === 0}
                  >
                    <ArrowUp size={15} />
                  </button>
                  <button
                    aria-label={`Bajar ${item.label}`}
                    onClick={() => move(index, 1)}
                    disabled={index === order.length - 1}
                  >
                    <ArrowDown size={15} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {!result && mode !== "chronology" && (
          <div className="association-list">
            {left.map((item) => (
              <label key={item.id}>
                <span>{item.label}</span>
                <select
                  aria-label={`Asociación para ${item.label}`}
                  value={mapping[item.id] ?? ""}
                  onChange={(event) =>
                    setMapping((current) => ({
                      ...current,
                      [item.id]: event.target.value,
                    }))
                  }
                >
                  <option value="">Elegir…</option>
                  {right.map((option) => (
                    <option value={option.id} key={option.id}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
        )}

        {!result ? (
          <div className="challenge-submit">
            {answer.error && <ErrorMessage error={answer.error} />}
            <button
              className="button button--primary"
              disabled={
                answer.isPending ||
                (mode !== "chronology" && Object.keys(mapping).length !== left.length)
              }
              onClick={() =>
                answer.mutate(
                  mode === "chronology" ? order.map((item) => item.id) : mapping,
                )
              }
            >
              Comprobar solución
            </button>
          </div>
        ) : (
          <div className="game-result challenge-result">
            <span className={`outcome outcome--${result.cognitive_outcome}`}>
              {result.correct ? "Relación recuperada" : "Mapa por ajustar"}
            </span>
            <h3>{result.reason}</h3>
            <p>{result.explanation}</p>
            <footer>
              <strong>+{result.score_delta} pts</strong>
              <button
                className="button button--primary"
                onClick={() => {
                  setState(result.next_state);
                  setResult(null);
                }}
              >
                {result.next_state.status === "completed" ? "Ver informe" : "Siguiente"}
              </button>
            </footer>
          </div>
        )}
      </article>
    </div>
  );
}
