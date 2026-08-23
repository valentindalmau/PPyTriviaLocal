import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, vi } from "vitest";

import { ReviewPage } from "./ReviewPage";

const card = {
  id: "card-1",
  knowledge_item_id: "item-1",
  card_type: "direct",
  front: "¿Cuál es la capital de Eslovenia?",
  back: "Liubliana",
  active: true,
  due_at: "2026-01-01T00:00:00Z",
  last_reviewed_at: null,
  item: {
    id: "item-1",
    kind: "place",
    language: "es",
    title: "Capital de Eslovenia",
    prompt: "¿Cuál es la capital de Eslovenia?",
    canonical_answer: "Liubliana",
    explanation: "No confundir con Bratislava.",
    category: "geografia",
    subcategory: "capitales",
    difficulty: 3,
    status: "verified",
    verification_level: "manual",
    normalized_answer: "liubliana",
    canonical_entity_id: null,
    volatile: false,
    valid_as_of: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    aliases: [],
    sources: [
      {
        id: "source-1",
        provider: "Wikidata",
        url: "https://www.wikidata.org/wiki/Q215",
        title: "Eslovenia",
        external_id: "Q215",
        license: "CC0",
        retrieved_at: "2026-01-01T00:00:00Z",
        language: "es",
        verification_notes: null,
        is_primary: true,
      },
    ],
    cards: [],
    vocabulary: null,
  },
};

afterEach(() => vi.unstubAllGlobals());

test("shows deterministic correction and manual FSRS ratings", async () => {
  const fetchMock = vi.fn(async (request: RequestInfo | URL, init?: RequestInit) => {
    const url = String(request);
    if (url.includes("/reviews/due")) {
      return new Response(JSON.stringify([card]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (url.endsWith("/reviews/sessions") && init?.method === "POST") {
      return new Response(
        JSON.stringify({
          id: "session-1",
          session_type: "daily_review",
          started_at: "2026-01-01T00:00:00Z",
          finished_at: null,
          configuration: {},
          question_count: 0,
          correct_count: 0,
          incorrect_count: 0,
          partial_count: 0,
          duration_ms: 0,
          categories: [],
          difficulty: null,
        }),
        { status: 201, headers: { "Content-Type": "application/json" } },
      );
    }
    if (url.includes("/answer") && init?.method === "POST") {
      return new Response(
        JSON.stringify({
          classification: "correct",
          normalized_answer: "liubliana",
          matched_value: "Liubliana",
          distance: 0,
          reason: "Coincide con la respuesta canónica o un alias.",
          suggested_rating: "good",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }
    throw new Error(`Solicitud inesperada: ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  const user = userEvent.setup();
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <ReviewPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );

  expect(await screen.findByText("¿Cuál es la capital de Eslovenia?")).toBeVisible();
  await user.type(screen.getByLabelText("Tu respuesta"), "Liubliana");
  await user.click(screen.getByRole("button", { name: "Comprobar" }));

  expect(await screen.findByText("Respuesta correcta")).toBeVisible();
  expect(screen.getByText("No confundir con Bratislava.")).toBeVisible();
  expect(screen.getByRole("button", { name: /Otra vez/ })).toBeVisible();
  expect(screen.getByRole("button", { name: /Fácil/ })).toBeVisible();
});
