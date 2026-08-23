import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Check,
  ExternalLink,
  FileCheck2,
  Pencil,
  ShieldAlert,
  X,
} from "lucide-react";
import { useState, type FormEvent } from "react";

import { api } from "../../api/client";
import { EmptyState, ErrorMessage, Loading } from "../../components/Feedback";
import type {
  CandidateList,
  GeneratedCandidate,
  KnowledgeItem,
} from "../../types";

const duplicateLabels: Record<string, string> = {
  external_id: "Mismo identificador externo",
  entity_id: "Misma entidad canónica",
  answer_category: "Misma respuesta y categoría",
  prompt: "Misma pregunta",
  fts: "Contenido textual parecido",
};

function CandidateCard({ candidate }: { candidate: GeneratedCandidate }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const invalidate = () =>
    queryClient.invalidateQueries({ queryKey: ["generation-candidates"] });
  const save = useMutation({
    mutationFn: (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      const form = new FormData(event.currentTarget);
      return api<GeneratedCandidate>(`/generation/candidates/${candidate.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          title: form.get("title"),
          prompt: form.get("prompt"),
          canonical_answer: form.get("canonical_answer"),
          explanation: form.get("explanation"),
          category: form.get("category"),
          difficulty: Number(form.get("difficulty")),
          volatile: form.get("volatile") === "on",
        }),
      });
    },
    onSuccess: () => {
      setEditing(false);
      void invalidate();
    },
  });
  const approve = useMutation({
    mutationFn: () =>
      api<KnowledgeItem>(`/generation/candidates/${candidate.id}/approve`, {
        method: "POST",
      }),
    onSuccess: invalidate,
  });
  const reject = useMutation({
    mutationFn: () =>
      api<GeneratedCandidate>(`/generation/candidates/${candidate.id}/reject`, {
        method: "POST",
      }),
    onSuccess: invalidate,
  });

  return (
    <article className="candidate-card">
      <header>
        <div>
          <span className="candidate-provider">{candidate.source_provider}</span>
          <span className="candidate-kind">{candidate.kind}</span>
          {candidate.generated_by_llm && <span className="candidate-flag">IA local</span>}
          {candidate.translated && <span className="candidate-flag">Traducido</span>}
        </div>
        <button
          className="icon-button"
          aria-label={`Editar ${candidate.title}`}
          onClick={() => setEditing((value) => !value)}
        >
          <Pencil size={16} />
        </button>
      </header>

      {editing ? (
        <form className="candidate-edit" onSubmit={(event) => save.mutate(event)}>
          <label>
            Título
            <input name="title" defaultValue={candidate.title} required />
          </label>
          <label>
            Pregunta
            <textarea name="prompt" defaultValue={candidate.prompt} rows={3} required />
          </label>
          <label>
            Respuesta canónica
            <input
              name="canonical_answer"
              defaultValue={candidate.canonical_answer}
              required
            />
          </label>
          <label>
            Explicación
            <textarea
              name="explanation"
              defaultValue={candidate.explanation}
              rows={3}
            />
          </label>
          <div className="setup-grid">
            <label>
              Categoría
              <input name="category" defaultValue={candidate.category} required />
            </label>
            <label>
              Dificultad
              <input
                name="difficulty"
                type="number"
                min="1"
                max="5"
                defaultValue={candidate.difficulty}
              />
            </label>
            <label className="check-row compact">
              <input
                name="volatile"
                type="checkbox"
                defaultChecked={candidate.volatile}
              />
              Contenido cambiante
            </label>
          </div>
          {save.error && <ErrorMessage error={save.error} />}
          <div className="inline-actions">
            <button className="button button--primary" disabled={save.isPending}>
              Guardar cambios
            </button>
            <button
              type="button"
              className="button button--ghost"
              onClick={() => setEditing(false)}
            >
              Cancelar
            </button>
          </div>
        </form>
      ) : (
        <>
          <h2>{candidate.title}</h2>
          <div className="candidate-question">
            <span>Pregunta</span>
            <strong>{candidate.prompt}</strong>
          </div>
          <div className="candidate-answer">
            <span>Respuesta canónica</span>
            <strong>{candidate.canonical_answer}</strong>
          </div>
          <p>{candidate.explanation}</p>
          <div className="candidate-meta">
            <span>{candidate.category.replaceAll("_", " ")}</span>
            <span>Dificultad {candidate.difficulty}</span>
            <span>{candidate.verification_level.replaceAll("_", " ")}</span>
            <span>{candidate.language.toUpperCase()}</span>
          </div>
        </>
      )}

      {candidate.sources.length > 0 ? (
        <div className="candidate-sources">
          <strong>Procedencia</strong>
          {candidate.sources.map((source) => (
            <a href={source.url} target="_blank" rel="noreferrer" key={source.url}>
              {source.provider}: {source.title}
              {source.license && <small>{source.license}</small>}
              <ExternalLink size={13} />
            </a>
          ))}
        </div>
      ) : (
        <div className="source-warning">
          <ShieldAlert size={17} />
          Borrador sin fuente: aprobalo solo si lo verificaste manualmente.
        </div>
      )}

      {!!candidate.duplicate_candidates.length && (
        <div className="duplicate-warning">
          <AlertTriangle size={18} />
          <div>
            <strong>Posible duplicado</strong>
            {candidate.duplicate_candidates.map((match) => (
              <span key={`${match.item_id}-${match.reason}`}>
                {match.title} · {duplicateLabels[match.reason] ?? match.reason}
              </span>
            ))}
          </div>
        </div>
      )}

      {(approve.error || reject.error) && (
        <ErrorMessage error={approve.error ?? reject.error} />
      )}
      <footer>
        <button
          className="button button--danger"
          onClick={() => reject.mutate()}
          disabled={reject.isPending || approve.isPending}
        >
          <X size={16} /> Rechazar
        </button>
        <button
          className="button button--primary"
          onClick={() => approve.mutate()}
          disabled={approve.isPending || reject.isPending || editing}
        >
          <Check size={16} /> Aprobar y crear tarjeta
        </button>
      </footer>
    </article>
  );
}

export function DraftReviewPage() {
  const [provider, setProvider] = useState("");
  const candidates = useQuery({
    queryKey: ["generation-candidates", provider],
    queryFn: () =>
      api<CandidateList>(
        `/generation/candidates?status=needs_review${
          provider ? `&provider=${encodeURIComponent(provider)}` : ""
        }`,
      ),
  });

  if (candidates.isLoading) return <Loading label="Cargando borradores…" />;
  if (candidates.error) return <ErrorMessage error={candidates.error} />;

  return (
    <div className="page review-queue-page">
      <header className="page-header review-queue-header">
        <div>
          <span className="eyebrow">Control de calidad</span>
          <h1>Revisión de borradores</h1>
          <p>Editá, contrastá la fuente y decidí qué merece entrar a tu memoria.</p>
        </div>
        <div className="queue-count">
          <FileCheck2 size={22} />
          <strong>{candidates.data?.needs_review ?? 0}</strong>
          <span>pendientes</span>
        </div>
      </header>

      <div className="queue-toolbar">
        <label>
          Fuente
          <select value={provider} onChange={(event) => setProvider(event.target.value)}>
            <option value="">Todas</option>
            <option value="wikidata">Wikidata</option>
            <option value="wikipedia">Wikipedia</option>
            <option value="wiktionary">Wiktionary</option>
            <option value="open_trivia_db">Open Trivia DB</option>
            <option value="ollama">Ollama</option>
            <option value="manual">Manual</option>
          </select>
        </label>
        <span>
          Aprobar crea un conocimiento verificado y su primera tarjeta FSRS.
        </span>
      </div>

      {!candidates.data?.items.length ? (
        <EmptyState
          title="No hay borradores pendientes"
        >
          Generá contenido o cargá una fuente manual para iniciar la revisión.
        </EmptyState>
      ) : (
        <div className="candidate-list">
          {candidates.data.items.map((candidate) => (
            <CandidateCard candidate={candidate} key={candidate.id} />
          ))}
        </div>
      )}
    </div>
  );
}
