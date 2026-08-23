import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cpu, HardDrive, RefreshCw, Save, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type { OllamaStatus, StudySettings } from "../../types";

export function SettingsPage() {
  const queryClient = useQueryClient();
  const settings = useQuery({
    queryKey: ["settings"],
    queryFn: () => api<StudySettings>("/settings"),
  });
  const [retention, setRetention] = useState(0.9);
  const [ignoreAccents, setIgnoreAccents] = useState(true);
  const [chatModel, setChatModel] = useState("");
  const [embeddingModel, setEmbeddingModel] = useState("");
  const [volatileDays, setVolatileDays] = useState(90);
  const [saved, setSaved] = useState(false);
  const ollama = useQuery({
    queryKey: ["ollama-models"],
    queryFn: () => api<OllamaStatus>("/ollama/models"),
    retry: false,
  });

  useEffect(() => {
    if (settings.data) {
      setRetention(settings.data.desired_retention);
      setIgnoreAccents(settings.data.ignore_accents);
      setChatModel(settings.data.ollama_chat_model ?? "");
      setEmbeddingModel(settings.data.ollama_embedding_model ?? "");
      setVolatileDays(settings.data.volatile_max_age_days);
    }
  }, [settings.data]);

  const save = useMutation({
    mutationFn: () =>
      api<StudySettings>("/settings", {
        method: "PATCH",
        body: JSON.stringify({
          desired_retention: retention,
          ignore_accents: ignoreAccents,
          ollama_chat_model: chatModel,
          ollama_embedding_model: embeddingModel,
          volatile_max_age_days: volatileDays,
        }),
      }),
    onSuccess: () => {
      setSaved(true);
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      window.setTimeout(() => setSaved(false), 2500);
    },
  });
  const testOllama = useMutation({
    mutationFn: () =>
      api<OllamaStatus>("/ollama/test", {
        method: "POST",
      }),
    onSuccess: (result) => {
      queryClient.setQueryData(["ollama-models"], result);
    },
  });

  if (settings.isLoading) return <Loading />;
  if (settings.error) return <ErrorMessage error={settings.error} />;

  return (
    <div className="page settings-page">
      <header className="page-header">
        <span className="eyebrow">Preferencias</span>
        <h1>Ajustes</h1>
        <p>Parámetros simples y explícitos para decidir cómo querés estudiar.</p>
      </header>

      <section className="settings-card">
        <div className="settings-card__heading">
          <div className="settings-icon">
            <ShieldCheck size={21} />
          </div>
          <div>
            <h2>Programación de memoria</h2>
            <p>FSRS calcula cuándo conviene volver a mostrar cada tarjeta.</p>
          </div>
        </div>
        <label className="range-setting">
          <span>
            <strong>Retención deseada</strong>
            <b>{Math.round(retention * 100)}%</b>
          </span>
          <input
            type="range"
            min="0.7"
            max="0.99"
            step="0.01"
            value={retention}
            onChange={(event) => setRetention(Number(event.target.value))}
          />
          <small>
            Un valor mayor aumenta la frecuencia de repaso. 90% es un punto de partida
            equilibrado.
          </small>
        </label>
        <label className="toggle-setting">
          <span>
            <strong>Ignorar tildes al comparar</strong>
            <small>La coincidencia se registra como frágil, no como acierto seguro.</small>
          </span>
          <input
            type="checkbox"
            checked={ignoreAccents}
            onChange={(event) => setIgnoreAccents(event.target.checked)}
          />
        </label>
        <label>
          Vigencia máxima del contenido volátil (días)
          <input
            type="number"
            min="1"
            max="3650"
            value={volatileDays}
            onChange={(event) => setVolatileDays(Number(event.target.value))}
          />
          <small>
            Al vencer, el contenido se bloquea en repasos y juegos hasta revalidarlo.
          </small>
        </label>
      </section>

      <section className="settings-card">
        <div className="settings-card__heading">
          <div className="settings-icon">
            <Cpu size={21} />
          </div>
          <div>
            <h2>Ollama opcional</h2>
            <p>
              Solo se usa al interpretar, redactar o traducir una solicitud explícita.
            </p>
          </div>
        </div>
        <div className={`connection-state ${ollama.data?.available ? "is-online" : ""}`}>
          <span className="status-dot" />
          <strong>
            {ollama.isLoading
              ? "Comprobando…"
              : ollama.data?.available
                ? `${ollama.data.models.length} modelos locales`
                : "Ollama no disponible"}
          </strong>
          <code>{ollama.data?.base_url ?? "http://127.0.0.1:11434"}</code>
          <button
            className="button button--ghost"
            onClick={() => testOllama.mutate()}
            disabled={testOllama.isPending}
          >
            <RefreshCw size={15} /> Probar conexión
          </button>
        </div>
        {ollama.data?.error && <p className="muted-note">{ollama.data.error}</p>}
        <div className="setup-grid">
          <label>
            Modelo de chat
            <select
              value={chatModel}
              onChange={(event) => setChatModel(event.target.value)}
            >
              <option value="">Sin seleccionar</option>
              {ollama.data?.models.map((model) => (
                <option value={model.name} key={model.name}>
                  {model.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Modelo de embeddings
            <select
              value={embeddingModel}
              onChange={(event) => setEmbeddingModel(event.target.value)}
            >
              <option value="">Sin seleccionar</option>
              {ollama.data?.models.map((model) => (
                <option value={model.name} key={model.name}>
                  {model.name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <small>
          Los embeddings quedan reservados para similitud y nunca reemplazan la
          verificación factual.
        </small>
      </section>

      <section className="settings-card">
        <div className="settings-card__heading">
          <div className="settings-icon">
            <HardDrive size={21} />
          </div>
          <div>
            <h2>Privacidad local</h2>
            <p>La aplicación escucha solamente en 127.0.0.1.</p>
          </div>
        </div>
        <div className="privacy-facts">
          <span>Sin autenticación</span>
          <span>Sin telemetría</span>
          <span>Sin servicios pagos</span>
          <span>SQLite local</span>
        </div>
      </section>

      {save.error && <ErrorMessage error={save.error} />}
      <button
        className="button button--primary settings-save"
        onClick={() => save.mutate()}
        disabled={save.isPending}
      >
        <Save size={17} /> {saved ? "Guardado" : save.isPending ? "Guardando…" : "Guardar ajustes"}
      </button>
    </div>
  );
}
