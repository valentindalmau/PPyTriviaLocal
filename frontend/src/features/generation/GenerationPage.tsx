import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Bot,
  DatabaseZap,
  ExternalLink,
  FileSearch,
  Languages,
  LibraryBig,
  Send,
  ShieldCheck,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type {
  GenerationProvider,
  GenerationRequest,
  GenerationSpec,
  SourceCapabilities,
  StudySettings,
} from "../../types";

const defaultSpec: GenerationSpec = {
  content_types: ["trivia"],
  categories: [],
  difficulty_min: 2,
  difficulty_max: 4,
  count: 10,
  language: "es",
  argentina_bias: 0,
  technology_bias: 0,
  exclude_mastered: true,
  require_sources: true,
  query: "",
};

const providers: Array<{
  value: GenerationProvider;
  label: string;
  description: string;
}> = [
  {
    value: "wikidata",
    label: "Wikidata",
    description: "Relaciones estructuradas auto-verificables.",
  },
  {
    value: "wikipedia",
    label: "Wikipedia",
    description: "Contexto breve que siempre requiere revisión.",
  },
  {
    value: "wiktionary",
    label: "Wiktionary",
    description: "Vocabulario abierto y estructura variable.",
  },
  {
    value: "open_trivia_db",
    label: "Open Trivia DB",
    description: "Preguntas originales en inglés, CC BY-SA.",
  },
  {
    value: "ollama",
    label: "Ollama",
    description: "Borradores locales sin fuentes inventadas.",
  },
];

export function GenerationPage() {
  const [requestText, setRequestText] = useState(
    "Generá 10 preguntas de historia argentina de dificultad media",
  );
  const [spec, setSpec] = useState(defaultSpec);
  const [provider, setProvider] = useState<GenerationProvider>("wikidata");
  const [template, setTemplate] = useState("countries_capitals");
  const [translate, setTranslate] = useState(false);
  const [lastRequest, setLastRequest] = useState<GenerationRequest | null>(null);

  const capabilities = useQuery({
    queryKey: ["generation-capabilities"],
    queryFn: () => api<SourceCapabilities>("/generation/capabilities"),
    retry: false,
  });
  const settings = useQuery({
    queryKey: ["settings"],
    queryFn: () => api<StudySettings>("/settings"),
  });
  const parse = useMutation({
    mutationFn: (useOllama: boolean) =>
      api<{
        spec: GenerationSpec;
        parser: "rules" | "ollama";
        warnings: string[];
      }>("/generation/parse", {
        method: "POST",
        body: JSON.stringify({
          text: requestText,
          use_ollama: useOllama,
          model: settings.data?.ollama_chat_model,
        }),
      }),
    onSuccess: (result) => setSpec(result.spec),
  });
  const run = useMutation({
    mutationFn: () =>
      api<GenerationRequest>("/generation/run", {
        method: "POST",
        body: JSON.stringify({
          original_text: requestText,
          spec,
          provider,
          model: settings.data?.ollama_chat_model,
          wikidata_template: template,
          translate_with_ollama: translate,
        }),
      }),
    onSuccess: setLastRequest,
  });
  const manual = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      api<GenerationRequest>("/generation/manual", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: setLastRequest,
  });

  function submitManual(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const sourceUrl = String(form.get("source_url") ?? "").trim();
    manual.mutate({
      kind: form.get("kind"),
      title: form.get("title"),
      prompt: form.get("prompt"),
      canonical_answer: form.get("canonical_answer"),
      explanation: form.get("explanation"),
      category: form.get("category"),
      difficulty: Number(form.get("difficulty")),
      verification_level: "unverified",
      source_url: sourceUrl || null,
      source_title: String(form.get("source_title") ?? "") || null,
      notes: String(form.get("notes") ?? "") || null,
    });
  }

  if (capabilities.isLoading || settings.isLoading) return <Loading />;

  function categories(value: string) {
    setSpec((current) => ({
      ...current,
      categories: value
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
    }));
  }

  return (
    <div className="page generation-page">
      <header className="page-header generation-hero">
        <div>
          <span className="eyebrow">Adquisición controlada</span>
          <h1>Generar contenido</h1>
          <p>
            Las fuentes crean candidatos. Nada entra al mazo hasta que lo revises y
            apruebes.
          </p>
        </div>
        <div className="generation-safety">
          <ShieldCheck size={22} />
          <strong>Revisión obligatoria</strong>
          <span>Sin activación automática</span>
        </div>
      </header>

      <section className="generation-flow" aria-label="Flujo de adquisición">
        {["Petición", "Especificación", "Fuentes", "Candidatos", "Revisión", "Mazo"].map(
          (step, index) => (
            <span key={step}>
              <b>{index + 1}</b>
              {step}
            </span>
          ),
        )}
      </section>

      <section className="generation-panel">
        <div className="section-title">
          <Bot size={20} />
          <div>
            <h2>1. Interpretar la petición</h2>
            <p>Funciona por reglas locales; Ollama mejora la interpretación si está activo.</p>
          </div>
        </div>
        <label>
          ¿Qué querés aprender?
          <textarea
            value={requestText}
            onChange={(event) => setRequestText(event.target.value)}
            rows={3}
          />
        </label>
        <div className="inline-actions">
          <button
            className="button button--primary"
            onClick={() => parse.mutate(false)}
            disabled={parse.isPending}
          >
            <FileSearch size={16} /> Interpretar localmente
          </button>
          <button
            className="button button--secondary"
            onClick={() => parse.mutate(true)}
            disabled={
              parse.isPending ||
              !capabilities.data?.ollama.available ||
              !settings.data?.ollama_chat_model
            }
          >
            <Bot size={16} /> Interpretar con Ollama
          </button>
          <span
            className={`source-status ${
              capabilities.data?.ollama.available ? "is-online" : ""
            }`}
          >
            Ollama {capabilities.data?.ollama.available ? "disponible" : "opcional"}
          </span>
        </div>
        {parse.error && <ErrorMessage error={parse.error} />}
      </section>

      <section className="generation-panel">
        <div className="section-title">
          <DatabaseZap size={20} />
          <div>
            <h2>2. Revisar la especificación</h2>
            <p>Estos límites se enviarán a la fuente elegida.</p>
          </div>
        </div>
        <div className="generation-spec-grid">
          <label>
            Cantidad
            <input
              aria-label="Cantidad de candidatos"
              type="number"
              min="1"
              max="50"
              value={spec.count}
              onChange={(event) =>
                setSpec({ ...spec, count: Number(event.target.value) })
              }
            />
          </label>
          <label>
            Dificultad mínima
            <input
              type="number"
              min="1"
              max="5"
              value={spec.difficulty_min}
              onChange={(event) =>
                setSpec({ ...spec, difficulty_min: Number(event.target.value) })
              }
            />
          </label>
          <label>
            Dificultad máxima
            <input
              type="number"
              min="1"
              max="5"
              value={spec.difficulty_max}
              onChange={(event) =>
                setSpec({ ...spec, difficulty_max: Number(event.target.value) })
              }
            />
          </label>
          <label>
            Idioma
            <input
              value={spec.language}
              onChange={(event) => setSpec({ ...spec, language: event.target.value })}
            />
          </label>
        </div>
        <label>
          Categorías
          <input
            value={spec.categories.join(", ")}
            onChange={(event) => categories(event.target.value)}
            placeholder="historia_argentina, ciencia"
          />
        </label>
        <label>
          Consulta para Wikipedia o Wiktionary
          <input
            value={spec.query}
            onChange={(event) => setSpec({ ...spec, query: event.target.value })}
          />
        </label>
        <div className="setup-options">
          <label className="check-row compact">
            <input
              type="checkbox"
              checked={spec.exclude_mastered}
              onChange={(event) =>
                setSpec({ ...spec, exclude_mastered: event.target.checked })
              }
            />
            Excluir dominado
          </label>
          <label className="check-row compact">
            <input type="checkbox" checked readOnly />
            Exigir procedencia cuando la fuente la ofrece
          </label>
        </div>
      </section>

      <section className="generation-panel">
        <div className="section-title">
          <LibraryBig size={20} />
          <div>
            <h2>3. Elegir fuente</h2>
            <p>Las consultas externas solo ocurren al pulsar el botón final.</p>
          </div>
        </div>
        <div className="provider-grid">
          {providers.map((item) => (
            <button
              key={item.value}
              type="button"
              className={provider === item.value ? "active" : ""}
              onClick={() => setProvider(item.value)}
            >
              <strong>{item.label}</strong>
              <span>{item.description}</span>
            </button>
          ))}
        </div>
        {provider === "wikidata" && (
          <label>
            Plantilla SPARQL
            <select value={template} onChange={(event) => setTemplate(event.target.value)}>
              {capabilities.data?.wikidata_templates.map((name) => (
                <option value={name} key={name}>
                  {name.replaceAll("_", " ")}
                </option>
              ))}
            </select>
          </label>
        )}
        {provider === "open_trivia_db" && (
          <div className="source-warning">
            <Languages size={18} />
            El original se conserva en inglés. Podés traducirlo con Ollama, pero seguirá
            marcado como generado y requerirá revisión.
          </div>
        )}
        {(provider === "open_trivia_db" || provider === "wikipedia") &&
          capabilities.data?.ollama.available && (
            <label className="check-row">
              <input
                type="checkbox"
                checked={translate}
                onChange={(event) => setTranslate(event.target.checked)}
              />
              Traducir o redactar con el modelo configurado
            </label>
          )}
        {run.error && <ErrorMessage error={run.error} />}
        <button
          className="button button--primary generation-run"
          onClick={() => run.mutate()}
          disabled={
            run.isPending ||
            (provider === "ollama" && !settings.data?.ollama_chat_model) ||
            (translate && !settings.data?.ollama_chat_model)
          }
        >
          <Send size={17} />
          {run.isPending ? "Consultando fuente…" : "Crear candidatos para revisión"}
        </button>
      </section>

      {lastRequest && (
        <section className="generation-complete">
          <ShieldCheck size={24} />
          <div>
            <strong>{lastRequest.generated_count} candidatos creados</strong>
            <span>Siguen fuera de la biblioteca activa.</span>
          </div>
          <Link className="button button--primary" to="/revision">
            Revisar ahora
          </Link>
        </section>
      )}

      <section className="generation-panel manual-source">
        <div className="section-title">
          <ExternalLink size={20} />
          <div>
            <h2>Fuente manual</h2>
            <p>Guardá una afirmación breve y su URL sin copiar páginas completas.</p>
          </div>
        </div>
        <div className="manual-links">
          {capabilities.data?.manual_references.map((reference) => (
            <a
              href={reference.url}
              target="_blank"
              rel="noreferrer"
              key={reference.url}
            >
              {reference.name} <ExternalLink size={13} />
            </a>
          ))}
        </div>
        <form className="manual-form" onSubmit={submitManual}>
          <div className="setup-grid">
            <label>
              Tipo
              <select name="kind" defaultValue="fact">
                <option value="fact">Dato</option>
                <option value="vocabulary">Vocabulario</option>
                <option value="concept">Concepto</option>
                <option value="person">Persona</option>
                <option value="place">Lugar</option>
              </select>
            </label>
            <label>
              Categoría
              <input name="category" required defaultValue="cultura_general" />
            </label>
            <label>
              Dificultad
              <input name="difficulty" type="number" min="1" max="5" defaultValue="3" />
            </label>
          </div>
          <label>
            Título
            <input name="title" required />
          </label>
          <label>
            Pregunta
            <textarea name="prompt" required rows={2} />
          </label>
          <label>
            Respuesta canónica
            <input name="canonical_answer" required />
          </label>
          <label>
            Explicación o definición breve
            <textarea name="explanation" rows={3} />
          </label>
          <div className="setup-grid">
            <label>
              URL de la fuente
              <input name="source_url" type="url" />
            </label>
            <label>
              Título de la fuente
              <input name="source_title" />
            </label>
          </div>
          <label>
            Notas de validación
            <input name="notes" />
          </label>
          {manual.error && <ErrorMessage error={manual.error} />}
          <button className="button button--secondary" disabled={manual.isPending}>
            Guardar en revisión
          </button>
        </form>
      </section>
    </div>
  );
}
