import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

import { DraftReviewPage } from "./DraftReviewPage";
import { GenerationPage } from "./GenerationPage";

function renderWithClient(component: React.ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>{component}</MemoryRouter>
    </QueryClientProvider>,
  );
}

const capabilities = {
  providers: [
    "wikidata",
    "wikipedia",
    "wiktionary",
    "open_trivia_db",
    "ollama",
    "manual",
  ],
  wikidata_templates: ["countries_capitals"],
  manual_references: [{ name: "DLE — RAE", url: "https://dle.rae.es/" }],
  ollama: {
    available: false,
    base_url: "http://127.0.0.1:11434",
    models: [],
    error: "No disponible",
  },
};

const settings = {
  desired_retention: 0.9,
  ignore_accents: true,
  ollama_chat_model: null,
  ollama_embedding_model: null,
};

afterEach(() => vi.unstubAllGlobals());

test("parses a natural-language request and creates review candidates", async () => {
  const fetchMock = vi.fn(
    async (request: RequestInfo | URL, init?: RequestInit) => {
      const url = String(request);
      if (url.endsWith("/generation/capabilities")) {
        return Response.json(capabilities);
      }
      if (url.endsWith("/settings")) {
        return Response.json(settings);
      }
      if (url.endsWith("/generation/parse") && init?.method === "POST") {
        return Response.json({
          parser: "rules",
          warnings: [],
          spec: {
            content_types: ["trivia"],
            categories: ["historia_argentina"],
            difficulty_min: 2,
            difficulty_max: 4,
            count: 15,
            language: "es",
            argentina_bias: 0.3,
            technology_bias: 0,
            exclude_mastered: true,
            require_sources: true,
            query: "historia argentina",
          },
        });
      }
      if (url.endsWith("/generation/run") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as {
          spec: { count: number };
          provider: string;
        };
        expect(body.spec.count).toBe(15);
        expect(body.provider).toBe("wikidata");
        return Response.json(
          {
            id: "request-1",
            original_text: "historia argentina",
            spec: body.spec,
            provider: "wikidata",
            status: "completed",
            requested_count: 15,
            generated_count: 2,
            errors: [],
            model_name: null,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
            finished_at: "2026-01-01T00:00:00Z",
            candidates: [],
          },
          { status: 201 },
        );
      }
      throw new Error(`Solicitud inesperada: ${url}`);
    },
  );
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  renderWithClient(<GenerationPage />);

  await screen.findByRole("heading", { name: "Generar contenido" });
  await user.click(screen.getByRole("button", { name: /Interpretar localmente/ }));
  expect(await screen.findByLabelText("Cantidad de candidatos")).toHaveValue(15);
  await user.click(
    screen.getByRole("button", { name: /Crear candidatos para revisión/ }),
  );
  expect(await screen.findByText("2 candidatos creados")).toBeVisible();
  expect(screen.getByRole("link", { name: "Revisar ahora" })).toBeVisible();
});

test("approves a reviewed candidate explicitly", async () => {
  let approved = false;
  const candidate = {
    id: "candidate-1",
    generation_request_id: "request-1",
    source_provider: "wikidata",
    kind: "place",
    language: "es",
    title: "Argentina — Buenos Aires",
    prompt: "¿Cuál es la capital de Argentina?",
    canonical_answer: "Buenos Aires",
    explanation: "Relación estructurada.",
    category: "geografia",
    subcategory: null,
    difficulty: 2,
    status: "needs_review",
    verification_level: "single_source",
    aliases: [],
    sources: [
      {
        provider: "Wikidata",
        url: "https://www.wikidata.org/wiki/Q414",
        title: "Argentina",
        external_id: "Q414",
        license: "CC0 1.0",
      },
    ],
    vocabulary: null,
    canonical_entity_id: "Q1486",
    volatile: false,
    valid_as_of: null,
    generated_by_llm: false,
    translated: false,
    duplicate_candidates: [],
    created_at: "2026-01-01T00:00:00Z",
    reviewed_at: null,
    promoted_item_id: null,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: RequestInfo | URL, init?: RequestInit) => {
      const url = String(request);
      if (url.includes("/generation/candidates?")) {
        return Response.json({
          items: approved ? [] : [candidate],
          total: approved ? 0 : 1,
          needs_review: approved ? 0 : 1,
        });
      }
      if (url.endsWith("/candidate-1/approve") && init?.method === "POST") {
        approved = true;
        return Response.json({
          id: "item-1",
          status: "verified",
          cards: [{ active: true }],
        });
      }
      throw new Error(`Solicitud inesperada: ${url}`);
    }),
  );
  const user = userEvent.setup();
  renderWithClient(<DraftReviewPage />);
  expect(await screen.findByText("Argentina — Buenos Aires")).toBeVisible();
  expect(
    screen.queryByText("CC BY-SA 4.0", { exact: false }),
  ).not.toBeInTheDocument();
  expect(screen.getByText("CC0 1.0")).toBeVisible();
  await user.click(screen.getByRole("button", { name: /Aprobar y crear tarjeta/ }));
  expect(await screen.findByText("No hay borradores pendientes")).toBeVisible();
});
