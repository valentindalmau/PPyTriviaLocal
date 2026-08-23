import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  BrainCircuit,
  CircleDot,
  GitCompareArrows,
  TimerReset,
} from "lucide-react";
import { Link } from "react-router-dom";

import { api } from "../../api/client";
import { ErrorMessage } from "../../components/Feedback";
import type { CompetitiveAnalytics } from "../../types";

const modes = [
  {
    to: "/trivia",
    title: "Trivia",
    label: "Velocidad y precisión",
    description: "Sin opciones, con filtros y reloj configurable.",
    icon: BrainCircuit,
    tone: "lime",
  },
  {
    to: "/diagnostico",
    title: "Diagnóstico",
    label: "Mapa de conocimiento",
    description: "Confianza, tiempos y sesión reanudable.",
    icon: CircleDot,
    tone: "cyan",
  },
  {
    to: "/rosco",
    title: "Rosco",
    label: "Presión competitiva",
    description: "Pasapalabra, letras y segunda vuelta.",
    icon: TimerReset,
    tone: "warm",
  },
  {
    to: "/desafios",
    title: "Desafíos",
    label: "Relaciones",
    description: "Contrastes, cronologías y asociaciones.",
    icon: GitCompareArrows,
    tone: "violet",
  },
];

export function TrainingPage() {
  const analytics = useQuery({
    queryKey: ["competitive-analytics"],
    queryFn: () => api<CompetitiveAnalytics>("/competitive/analytics"),
  });

  return (
    <div className="page">
      <header className="page-header page-header--split">
        <div>
          <span className="eyebrow">Fase 2</span>
          <h1>Entrenamiento competitivo</h1>
          <p>
            Elegí el tipo de presión que querés entrenar. Todos los resultados vuelven
            al mismo sistema de memoria.
          </p>
        </div>
        <Link className="button button--secondary" to="/analitica">
          Ver analítica <ArrowRight size={17} />
        </Link>
      </header>
      {analytics.error && <ErrorMessage error={analytics.error} />}
      <section className="training-summary">
        <div>
          <span>Sesiones</span>
          <strong>{analytics.data?.completed_sessions ?? 0}</strong>
        </div>
        <div>
          <span>Recuperación segura</span>
          <strong>{analytics.data?.secure_rate ?? 0}%</strong>
        </div>
        <div>
          <span>Conocimiento frágil</span>
          <strong>{analytics.data?.fragile_rate ?? 0}%</strong>
        </div>
        <div>
          <span>Desconocido</span>
          <strong>{analytics.data?.unknown_rate ?? 0}%</strong>
        </div>
      </section>
      <section className="mode-grid">
        {modes.map(({ to, title, label, description, icon: Icon, tone }) => (
          <Link className={`mode-card mode-card--${tone}`} to={to} key={to}>
            <Icon size={25} />
            <span>{label}</span>
            <h2>{title}</h2>
            <p>{description}</p>
            <b>
              Entrar <ArrowRight size={16} />
            </b>
          </Link>
        ))}
      </section>
    </div>
  );
}

