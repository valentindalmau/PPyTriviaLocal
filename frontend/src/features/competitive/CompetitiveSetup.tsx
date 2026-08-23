import { Clock3, Play } from "lucide-react";
import { useState, type FormEvent } from "react";

import type { CompetitiveMode } from "../../types";

export interface CompetitiveSetupPayload {
  mode: CompetitiveMode;
  count: number;
  categories: string[];
  difficulty_min: number;
  difficulty_max: number;
  timed_seconds: number | null;
  letters: string[];
  include_new: boolean;
  include_reviewed: boolean;
}

export function CompetitiveSetup({
  mode,
  busy,
  onStart,
}: {
  mode: CompetitiveMode;
  busy: boolean;
  onStart: (payload: CompetitiveSetupPayload) => void;
}) {
  const [timed, setTimed] = useState(mode === "trivia" || mode === "rosco");
  const defaultCount = mode === "rosco" ? 27 : 10;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const categories = String(form.get("categories") ?? "")
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean);
    const letters = String(form.get("letters") ?? "")
      .split("")
      .map((value) => value.trim().toUpperCase())
      .filter(Boolean);
    onStart({
      mode,
      count: Number(form.get("count")),
      categories,
      difficulty_min: Number(form.get("difficulty_min")),
      difficulty_max: Number(form.get("difficulty_max")),
      timed_seconds: timed ? Number(form.get("timed_seconds")) : null,
      letters,
      include_new: form.get("include_new") === "on",
      include_reviewed: form.get("include_reviewed") === "on",
    });
  }

  return (
    <form className="competitive-setup" onSubmit={submit}>
      <div className="setup-grid">
        <label>
          Preguntas
          <input
            name="count"
            type="number"
            min="1"
            max="50"
            defaultValue={defaultCount}
          />
        </label>
        <label>
          Dificultad mínima
          <select name="difficulty_min" defaultValue="1">
            {[1, 2, 3, 4, 5].map((value) => (
              <option value={value} key={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
        <label>
          Dificultad máxima
          <select name="difficulty_max" defaultValue="5">
            {[1, 2, 3, 4, 5].map((value) => (
              <option value={value} key={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        Categorías
        <input
          name="categories"
          placeholder="argentina, tecnologia, vocabulario (vacío = todas)"
        />
      </label>
      {mode === "rosco" && (
        <label>
          Letras
          <input
            name="letters"
            defaultValue="ABCDEFGHIJKLMNÑOPQRSTUVWXYZ"
            placeholder="ABCDEFGHIJ…"
          />
        </label>
      )}
      <div className="setup-options">
        <label className="check-row compact">
          <input name="include_new" type="checkbox" defaultChecked />
          Contenido nuevo
        </label>
        <label className="check-row compact">
          <input name="include_reviewed" type="checkbox" defaultChecked />
          Contenido repasado
        </label>
        <label className="check-row compact">
          <input
            type="checkbox"
            checked={timed}
            onChange={(event) => setTimed(event.target.checked)}
          />
          Con reloj
        </label>
      </div>
      {timed && (
        <label className="time-field">
          <Clock3 size={17} />
          Tiempo total
          <select name="timed_seconds" defaultValue={mode === "rosco" ? "150" : "120"}>
            <option value="60">1 minuto</option>
            <option value="120">2 minutos</option>
            <option value="150">2:30 minutos</option>
            <option value="300">5 minutos</option>
            <option value="600">10 minutos</option>
          </select>
        </label>
      )}
      <button className="button button--primary setup-submit" disabled={busy}>
        <Play size={17} /> {busy ? "Preparando…" : "Comenzar"}
      </button>
    </form>
  );
}
