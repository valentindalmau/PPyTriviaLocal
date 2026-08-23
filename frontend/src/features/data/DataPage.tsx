import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArchiveRestore,
  DatabaseBackup,
  Download,
  FileJson,
  Upload,
} from "lucide-react";
import { useRef, useState } from "react";

import { api } from "../../api/client";
import { ErrorMessage, Loading } from "../../components/Feedback";
import type { Backup, ImportResult } from "../../types";

const dateFormat = new Intl.DateTimeFormat("es-AR", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function DataPage() {
  const queryClient = useQueryClient();
  const fileInput = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState("");
  const backups = useQuery({
    queryKey: ["backups"],
    queryFn: () => api<Backup[]>("/backups"),
  });
  const seed = useMutation({
    mutationFn: () => api<ImportResult>("/import/diagnostic", { method: "POST" }),
    onSuccess: (result) => {
      setMessage(
        `Diagnóstico listo: ${result.created} creados, ${result.skipped} ya existentes.`,
      );
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
  const competitive = useMutation({
    mutationFn: () => api<ImportResult>("/import/competitive", { method: "POST" }),
    onSuccess: (result) => {
      setMessage(
        `Academia competitiva lista: ${result.created} creados, ${result.skipped} ya existentes.`,
      );
      void queryClient.invalidateQueries();
    },
  });
  const backup = useMutation({
    mutationFn: () => api<Backup>("/backups", { method: "POST" }),
    onSuccess: () => {
      setMessage("Backup SQLite creado correctamente.");
      void queryClient.invalidateQueries({ queryKey: ["backups"] });
    },
  });
  const restore = useMutation({
    mutationFn: (id: string) =>
      api<void>(`/backups/${id}/restore`, {
        method: "POST",
        body: JSON.stringify({ confirmation: "RESTAURAR" }),
      }),
    onSuccess: () => {
      setMessage("Base restaurada. Recargá la página para leer el estado recuperado.");
      void queryClient.invalidateQueries();
    },
  });
  const importJson = useMutation({
    mutationFn: (payload: unknown) =>
      api<ImportResult>("/import/json", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (result) => {
      setMessage(`Importación lista: ${result.created} creados, ${result.skipped} omitidos.`);
      void queryClient.invalidateQueries();
    },
  });

  async function pickFile(file?: File) {
    if (!file) return;
    const payload: unknown = JSON.parse(await file.text());
    importJson.mutate(payload);
  }

  return (
    <div className="page">
      <header className="page-header">
        <span className="eyebrow">Portabilidad local</span>
        <h1>Datos y backups</h1>
        <p>Tu base es un archivo SQLite. Exportala, movela o restaurala cuando quieras.</p>
      </header>

      {message && <div className="notice">{message}</div>}
      {(seed.error ||
        competitive.error ||
        backup.error ||
        restore.error ||
        importJson.error) && (
        <ErrorMessage
          error={
            seed.error ??
            competitive.error ??
            backup.error ??
            restore.error ??
            importJson.error
          }
        />
      )}

      <section className="action-grid">
        <article className="action-card action-card--accent">
          <FileJson size={23} />
          <div>
            <h2>Diagnóstico inicial</h2>
            <p>Importá el mazo curado de cultura, vocabulario, Argentina y tecnología.</p>
          </div>
          <button
            className="button button--light"
            onClick={() => seed.mutate()}
            disabled={seed.isPending}
          >
            <Upload size={17} /> {seed.isPending ? "Importando…" : "Importar diagnóstico"}
          </button>
        </article>
        <article className="action-card action-card--accent">
          <FileJson size={23} />
          <div>
            <h2>Academia competitiva</h2>
            <p>
              Vocabulario equilibrado para Rosco y trivia canónica curada.
              Sin rarezas arbitrarias, localidades infinitas ni tablas atomizadas.
            </p>
          </div>
          <button
            className="button button--light"
            onClick={() => competitive.mutate()}
            disabled={competitive.isPending}
          >
            <Upload size={17} />{" "}
            {competitive.isPending
              ? "Instalando academia…"
              : "Instalar academia competitiva"}
          </button>
        </article>
        <article className="action-card">
          <DatabaseBackup size={23} />
          <div>
            <h2>Snapshot SQLite</h2>
            <p>Crea una copia coherente y fechada, incluso mientras WAL está activo.</p>
          </div>
          <button
            className="button button--secondary"
            onClick={() => backup.mutate()}
            disabled={backup.isPending}
          >
            <DatabaseBackup size={17} /> {backup.isPending ? "Creando…" : "Crear backup"}
          </button>
        </article>
        <article className="action-card">
          <Download size={23} />
          <div>
            <h2>Exportar</h2>
            <p>Formato JSON completo para reimportar o CSV para inspección.</p>
          </div>
          <div className="button-row">
            <a className="button button--secondary" href="/api/export/json">
              JSON
            </a>
            <a className="button button--secondary" href="/api/export/knowledge.csv">
              Conocimientos CSV
            </a>
            <a className="button button--secondary" href="/api/export/reviews.csv">
              Historial CSV
            </a>
          </div>
        </article>
        <article className="action-card">
          <Upload size={23} />
          <div>
            <h2>Importar JSON</h2>
            <p>Los duplicados exactos se omiten; nada existente se borra automáticamente.</p>
          </div>
          <input
            ref={fileInput}
            hidden
            type="file"
            accept="application/json,.json"
            onChange={(event) => void pickFile(event.target.files?.[0])}
          />
          <button
            className="button button--secondary"
            onClick={() => fileInput.current?.click()}
            disabled={importJson.isPending}
          >
            <Upload size={17} /> Elegir archivo
          </button>
        </article>
      </section>

      <section className="panel backup-panel">
        <div className="panel__header">
          <div>
            <span className="eyebrow">Historial local</span>
            <h2>Backups disponibles</h2>
          </div>
        </div>
        {backups.isLoading && <Loading />}
        {backups.error && <ErrorMessage error={backups.error} />}
        {backups.data?.length ? (
          <div className="backup-list">
            {backups.data.map((item) => (
              <div className="backup-row" key={item.id}>
                <div className="file-icon">DB</div>
                <div>
                  <strong>{item.filename}</strong>
                  <span>
                    {dateFormat.format(new Date(item.created_at))} ·{" "}
                    {(item.size_bytes / 1024).toFixed(1)} KB
                  </span>
                </div>
                <button
                  className="button button--ghost"
                  disabled={restore.isPending}
                  onClick={() => {
                    if (
                      window.confirm(
                        "Esto reemplazará la base actual por el backup elegido. ¿Continuar?",
                      )
                    ) {
                      restore.mutate(item.id);
                    }
                  }}
                >
                  <ArchiveRestore size={16} /> Restaurar
                </button>
              </div>
            ))}
          </div>
        ) : (
          !backups.isLoading && <p className="panel__empty">Todavía no creaste backups.</p>
        )}
      </section>
    </div>
  );
}
