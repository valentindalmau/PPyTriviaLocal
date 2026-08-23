import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ExternalLink,
  Filter,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type {
  ItemList,
  ItemStatus,
  KnowledgeItem,
  KnowledgeRelation,
  ReviewHistoryEntry,
} from "../../types";
import { ItemForm, type ItemPayload } from "./ItemForm";

const statusLabel: Record<ItemStatus, string> = {
  draft: "Borrador",
  needs_review: "Revisar",
  verified: "Verificado",
  rejected: "Rechazado",
  archived: "Archivado",
};

export function LibraryPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [kind, setKind] = useState("");
  const [difficulty, setDifficulty] = useState("");
  const [special, setSpecial] = useState("");
  const [relationTarget, setRelationTarget] = useState("");
  const [relationType, setRelationType] = useState("related_to");
  const [createOpen, setCreateOpen] = useState(false);
  const [selected, setSelected] = useState<KnowledgeItem | null>(null);
  const [searchParams] = useSearchParams();

  const params = new URLSearchParams();
  if (search) params.set("q", search);
  if (status) params.set("status", status);
  if (kind) params.set("kind", kind);
  if (difficulty) params.set("difficulty", difficulty);
  if (special === "volatile") params.set("volatile", "true");
  if (special === "without_source") params.set("without_source", "true");
  if (special === "new") params.set("study_state", "new");
  if (special === "reviewed") params.set("study_state", "reviewed");
  params.set("limit", "100");

  const items = useQuery({
    queryKey: ["items", search, status, kind, difficulty, special],
    queryFn: () => api<ItemList>(`/items?${params}`),
  });
  const relations = useQuery({
    queryKey: ["item-relations", selected?.id],
    queryFn: () =>
      api<KnowledgeRelation[]>(`/quality/items/${selected?.id}/relations`),
    enabled: Boolean(selected),
  });
  const history = useQuery({
    queryKey: ["item-history", selected?.id],
    queryFn: () =>
      api<ReviewHistoryEntry[]>(`/quality/items/${selected?.id}/history`),
    enabled: Boolean(selected),
  });
  const refreshSelected = async (id: string) => {
    setSelected(await api<KnowledgeItem>(`/items/${id}`));
    void queryClient.invalidateQueries({ queryKey: ["items"] });
    void queryClient.invalidateQueries({ queryKey: ["quality-overview"] });
  };
  const itemAction = useMutation({
    mutationFn: async ({
      id,
      path = "",
      method = "PATCH",
      body,
    }: {
      id: string;
      path?: string;
      method?: "PATCH" | "POST" | "DELETE";
      body?: unknown;
    }) => {
      await api(`/items/${id}${path}`, {
        method,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
      await refreshSelected(id);
    },
  });
  const relationAction = useMutation({
    mutationFn: () =>
      api(`/quality/items/${selected?.id}/relations`, {
        method: "POST",
        body: JSON.stringify({
          target_item_id: relationTarget,
          relation_type: relationType,
        }),
      }),
    onSuccess: () => {
      setRelationTarget("");
      void queryClient.invalidateQueries({
        queryKey: ["item-relations", selected?.id],
      });
      void queryClient.invalidateQueries({ queryKey: ["quality-overview"] });
    },
  });

  useEffect(() => {
    const linkedId = searchParams.get("item");
    if (linkedId && linkedId !== selected?.id) {
      void api<KnowledgeItem>(`/items/${linkedId}`).then(setSelected);
    }
  }, [searchParams, selected?.id]);
  const create = useMutation({
    mutationFn: (payload: ItemPayload) =>
      api<KnowledgeItem>("/items", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: (item) => {
      void queryClient.invalidateQueries({ queryKey: ["items"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      setCreateOpen(false);
      setSelected(item);
    },
  });

  return (
    <div className="page">
      <header className="page-header page-header--split">
        <div>
          <span className="eyebrow">Base de conocimiento</span>
          <h1>Biblioteca</h1>
          <p>Cada dato conserva su respuesta, procedencia y estado de verificación.</p>
        </div>
        <button className="button button--primary" onClick={() => setCreateOpen(true)}>
          <Plus size={18} /> Nuevo conocimiento
        </button>
      </header>

      <div className="toolbar">
        <label className="search-field">
          <Search size={18} />
          <input
            aria-label="Buscar en la biblioteca"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Buscar pregunta, respuesta o categoría…"
          />
        </label>
        <label className="select-field">
          <Filter size={17} />
          <select
            aria-label="Filtrar por estado"
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option value="">Todos los estados</option>
            <option value="verified">Verificados</option>
            <option value="needs_review">Por revisar</option>
            <option value="archived">Archivados</option>
          </select>
        </label>
        <label className="select-field">
          <select
            aria-label="Filtrar por tipo"
            value={kind}
            onChange={(event) => setKind(event.target.value)}
          >
            <option value="">Todos los tipos</option>
            <option value="vocabulary">Vocabulario</option>
            <option value="fact">Hechos</option>
            <option value="concept">Conceptos</option>
            <option value="person">Personas</option>
            <option value="place">Lugares</option>
            <option value="date">Fechas</option>
          </select>
        </label>
        <label className="select-field">
          <select
            aria-label="Filtrar por dificultad"
            value={difficulty}
            onChange={(event) => setDifficulty(event.target.value)}
          >
            <option value="">Toda dificultad</option>
            {[1, 2, 3, 4, 5].map((value) => (
              <option key={value} value={value}>
                Dificultad {value}
              </option>
            ))}
          </select>
        </label>
        <label className="select-field">
          <select
            aria-label="Filtros de calidad"
            value={special}
            onChange={(event) => setSpecial(event.target.value)}
          >
            <option value="">Todos los conocimientos</option>
            <option value="new">Nuevos</option>
            <option value="reviewed">Ya repasados</option>
            <option value="volatile">Volátiles</option>
            <option value="without_source">Sin fuente</option>
          </select>
        </label>
      </div>

      {items.isLoading && <Loading />}
      {items.error && <ErrorMessage error={items.error} />}
      {items.data && (
        <div className="library-layout">
          <section className="library-table" aria-label="Conocimientos">
            <div className="library-table__head">
              <span>Conocimiento</span>
              <span>Categoría</span>
              <span>Dificultad</span>
              <span>Estado</span>
            </div>
            {items.data.items.map((item) => (
              <button
                key={item.id}
                className={`library-row ${selected?.id === item.id ? "is-selected" : ""}`}
                onClick={() => setSelected(item)}
              >
                <span>
                  <strong>{item.title}</strong>
                  <small>{item.prompt}</small>
                </span>
                <span>{item.category.replaceAll("_", " ")}</span>
                <span className="difficulty" aria-label={`Dificultad ${item.difficulty}`}>
                  {Array.from({ length: 5 }, (_, index) => (
                    <i key={index} className={index < item.difficulty ? "filled" : ""} />
                  ))}
                </span>
                <span className={`status status--${item.status}`}>
                  {statusLabel[item.status]}
                </span>
              </button>
            ))}
            {!items.data.items.length && (
              <p className="panel__empty">No hay conocimientos para estos filtros.</p>
            )}
          </section>

          {selected && (
            <aside className="item-detail">
              <button
                className="icon-button item-detail__close"
                aria-label="Cerrar detalle"
                onClick={() => setSelected(null)}
              >
                <X size={18} />
              </button>
              <span className="eyebrow">{selected.kind}</span>
              <h2>{selected.title}</h2>
              <div className="detail-block">
                <span>Pregunta</span>
                <p>{selected.prompt}</p>
              </div>
              <div className="detail-answer">
                <span>Respuesta</span>
                <strong>{selected.canonical_answer}</strong>
              </div>
              {selected.explanation && (
                <div className="detail-block">
                  <span>Explicación</span>
                  <p>{selected.explanation}</p>
                </div>
              )}
              {!!selected.aliases.length && (
                <div className="detail-block">
                  <span>Aliases aceptados</span>
                  <div className="chip-row">
                    {selected.aliases.map((alias) => (
                      <span className="chip" key={alias.id}>
                        {alias.alias}
                      </span>
                    ))}
                  </div>
                </div>
              )}
              <div className="detail-block">
                <span>Fuentes</span>
                {selected.sources.length ? (
                  selected.sources.map((source) => (
                    <a
                      className="source-link"
                      href={source.url}
                      target="_blank"
                      rel="noreferrer"
                      key={source.id}
                    >
                      <span>
                        <strong>{source.provider}</strong>
                        <small>{source.title}</small>
                      </span>
                      <ExternalLink size={15} />
                    </a>
                  ))
                ) : (
                  <p className="muted">Sin fuente registrada.</p>
                )}
              </div>
              <footer>
                {selected.cards.filter((card) => card.active).length} tarjeta activa
              </footer>
              {itemAction.error && <ErrorMessage error={itemAction.error} />}
              <div className="item-actions">
                <button
                  className="button button--secondary"
                  onClick={() => {
                    const title = window.prompt("Nuevo título", selected.title);
                    const prompt = window.prompt("Nueva pregunta", selected.prompt);
                    const answer = window.prompt(
                      "Respuesta canónica",
                      selected.canonical_answer,
                    );
                    if (title && prompt && answer) {
                      itemAction.mutate({
                        id: selected.id,
                        body: {
                          title,
                          prompt,
                          canonical_answer: answer,
                        },
                      });
                    }
                  }}
                >
                  <Pencil size={15} /> Editar
                </button>
                <button
                  className="button button--secondary"
                  onClick={() => {
                    const alias = window.prompt("Alias aceptado");
                    if (alias) {
                      itemAction.mutate({
                        id: selected.id,
                        path: "/aliases",
                        method: "POST",
                        body: { alias },
                      });
                    }
                  }}
                >
                  <Plus size={15} /> Alias
                </button>
                <button
                  className="button button--secondary"
                  onClick={() => {
                    const url = window.prompt("URL de la fuente");
                    const provider = window.prompt("Proveedor", "manual");
                    if (url && provider) {
                      itemAction.mutate({
                        id: selected.id,
                        path: "/sources",
                        method: "POST",
                        body: { url, provider, title: selected.title },
                      });
                    }
                  }}
                >
                  <ExternalLink size={15} /> Fuente
                </button>
                <button
                  className="button button--secondary"
                  onClick={() =>
                    itemAction.mutate({
                      id: selected.id,
                      path: "/cards/regenerate",
                      method: "POST",
                    })
                  }
                >
                  <RefreshCw size={15} /> Regenerar tarjeta
                </button>
                {selected.volatile && (
                  <button
                    className="button button--primary"
                    onClick={() =>
                      itemAction.mutate({
                        id: selected.id,
                        body: { valid_as_of: new Date().toISOString() },
                      })
                    }
                  >
                    Revalidar hoy
                  </button>
                )}
                <button
                  className="button button--ghost"
                  onClick={() =>
                    itemAction.mutate({
                      id: selected.id,
                      method: "DELETE",
                    })
                  }
                >
                  <Archive size={15} /> Archivar
                </button>
              </div>
              <div className="detail-block">
                <span>Relaciones</span>
                {relations.data?.map((relation) => (
                  <p key={relation.id}>
                    {relation.relation_type.replaceAll("_", " ")} ·{" "}
                    {relation.source_item_id === selected.id
                      ? relation.target_title
                      : relation.source_title}
                  </p>
                ))}
                {!relations.data?.length && <p className="muted">Sin relaciones.</p>}
                <div className="relation-form">
                  <select
                    aria-label="Tipo de relación"
                    value={relationType}
                    onChange={(event) => setRelationType(event.target.value)}
                  >
                    <option value="related_to">Relacionado con</option>
                    <option value="confusable_with">Confundible con</option>
                    <option value="part_of">Parte de</option>
                    <option value="contrasts_with">Contrasta con</option>
                  </select>
                  <select
                    aria-label="Conocimiento relacionado"
                    value={relationTarget}
                    onChange={(event) => setRelationTarget(event.target.value)}
                  >
                    <option value="">Elegir conocimiento…</option>
                    {items.data.items
                      .filter((item) => item.id !== selected.id)
                      .map((item) => (
                        <option value={item.id} key={item.id}>
                          {item.title}
                        </option>
                      ))}
                  </select>
                  <button
                    className="button button--ghost"
                    disabled={!relationTarget || relationAction.isPending}
                    onClick={() => relationAction.mutate()}
                  >
                    Vincular
                  </button>
                </div>
              </div>
              <div className="detail-block">
                <span>Historial de memoria</span>
                {history.data?.slice(0, 5).map((review) => (
                  <p key={review.id}>
                    {new Date(review.reviewed_at).toLocaleDateString("es-AR")} ·{" "}
                    {review.classification.replaceAll("_", " ")} ·{" "}
                    {(review.response_time_ms / 1000).toFixed(1)} s
                  </p>
                ))}
                {!history.data?.length && <p className="muted">Todavía sin repasos.</p>}
              </div>
            </aside>
          )}
        </div>
      )}

      {createOpen && (
        <div className="modal-backdrop" role="presentation">
          <section className="modal" role="dialog" aria-modal="true" aria-label="Nuevo conocimiento">
            <header>
              <div>
                <span className="eyebrow">Entrada manual</span>
                <h2>Nuevo conocimiento</h2>
              </div>
              <button
                className="icon-button"
                aria-label="Cerrar"
                onClick={() => setCreateOpen(false)}
              >
                <X size={20} />
              </button>
            </header>
            {create.error && <ErrorMessage error={create.error} />}
            <ItemForm onSubmit={(payload) => create.mutate(payload)} busy={create.isPending} />
          </section>
        </div>
      )}
    </div>
  );
}
