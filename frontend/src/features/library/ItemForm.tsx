import { useState, type FormEvent } from "react";

import type { ItemKind, ItemStatus } from "../../types";

export interface ItemPayload {
  kind: ItemKind;
  title: string;
  prompt: string;
  canonical_answer: string;
  explanation: string;
  category: string;
  difficulty: number;
  status: ItemStatus;
  verification_level: "manual" | "unverified";
  aliases: Array<{ alias: string; is_preferred: boolean }>;
  sources: Array<{
    provider: string;
    url: string;
    title: string;
    is_primary: boolean;
  }>;
  tags: string[];
  create_card: boolean;
}

export function ItemForm({
  onSubmit,
  busy,
}: {
  onSubmit: (payload: ItemPayload) => void;
  busy: boolean;
}) {
  const [verified, setVerified] = useState(true);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const sourceUrl = String(form.get("source_url") ?? "").trim();
    const aliases = String(form.get("aliases") ?? "")
      .split(",")
      .map((alias) => alias.trim())
      .filter(Boolean)
      .map((alias) => ({ alias, is_preferred: false }));
    onSubmit({
      kind: String(form.get("kind")) as ItemKind,
      title: String(form.get("title")),
      prompt: String(form.get("prompt")),
      canonical_answer: String(form.get("answer")),
      explanation: String(form.get("explanation")),
      category: String(form.get("category")),
      difficulty: Number(form.get("difficulty")),
      status: verified ? "verified" : "needs_review",
      verification_level: verified ? "manual" : "unverified",
      aliases,
      sources: sourceUrl
        ? [
            {
              provider: "Manual",
              url: sourceUrl,
              title: String(form.get("source_title") || sourceUrl),
              is_primary: true,
            },
          ]
        : [],
      tags: [],
      create_card: true,
    });
  }

  return (
    <form className="item-form" onSubmit={submit}>
      <div className="form-row">
        <label>
          Tipo
          <select name="kind" defaultValue="fact">
            <option value="fact">Dato</option>
            <option value="vocabulary">Vocabulario</option>
            <option value="concept">Concepto</option>
            <option value="person">Persona</option>
            <option value="place">Lugar</option>
            <option value="work">Obra</option>
            <option value="question">Pregunta</option>
          </select>
        </label>
        <label>
          Dificultad
          <select name="difficulty" defaultValue="3">
            {[1, 2, 3, 4, 5].map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label>
        Título
        <input name="title" required maxLength={240} placeholder="Paz de Westfalia" />
      </label>
      <label>
        Pregunta
        <textarea
          name="prompt"
          required
          rows={3}
          placeholder="¿Qué querés poder recuperar?"
        />
      </label>
      <label>
        Respuesta canónica
        <input name="answer" required placeholder="La respuesta inequívoca" />
      </label>
      <label>
        Explicación
        <textarea name="explanation" rows={3} placeholder="Contexto breve y útil" />
      </label>
      <div className="form-row">
        <label>
          Categoría
          <input name="category" required placeholder="historia" />
        </label>
        <label>
          Aliases
          <input name="aliases" placeholder="variante 1, variante 2" />
        </label>
      </div>
      <div className="form-row">
        <label>
          URL de fuente
          <input name="source_url" type="url" placeholder="https://…" />
        </label>
        <label>
          Título de fuente
          <input name="source_title" placeholder="Nombre de la referencia" />
        </label>
      </div>
      <label className="check-row">
        <input
          type="checkbox"
          checked={verified}
          onChange={(event) => setVerified(event.target.checked)}
        />
        <span>
          <strong>Validé este dato manualmente</strong>
          <small>
            Si lo desmarcás, quedará pendiente de revisión y su tarjeta no se activará.
          </small>
        </span>
      </label>
      <button className="button button--primary" disabled={busy}>
        {busy ? "Guardando…" : "Guardar conocimiento"}
      </button>
    </form>
  );
}

