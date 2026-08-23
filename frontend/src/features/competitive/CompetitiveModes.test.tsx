import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, vi } from "vitest";

import { ChallengesPage } from "./ChallengesPage";
import { KnowledgeGame } from "./KnowledgeGame";

const baseState = {
  id: "session-1",
  mode: "trivia",
  status: "active",
  started_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  finished_at: null,
  current_index: 0,
  round_number: 1,
  total: 1,
  passed: 0,
  elapsed_ms: 0,
  remaining_ms: 60_000,
  score: 0,
  correct_count: 0,
  incorrect_count: 0,
  partial_count: 0,
  secure_count: 0,
  fragile_count: 0,
  unknown_count: 0,
  question: {
    kind: "knowledge",
    key: "item-1",
    prompt: "¿Cuál es la capital de Eslovenia?",
    title: "Capital de Eslovenia",
    category: "geografia",
    difficulty: 3,
    position: 1,
    total: 1,
    round_number: 1,
    letter: null,
    letter_rule: null,
    payload: null,
  },
};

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

afterEach(() => vi.unstubAllGlobals());

test("trivia records confidence and reveals secure knowledge", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: RequestInfo | URL, init?: RequestInit) => {
      const url = String(request);
      if (url.endsWith("/competitive/sessions") && init?.method === "POST") {
        return Response.json(baseState, { status: 201 });
      }
      if (url.endsWith("/answer") && init?.method === "POST") {
        return Response.json({
          classification: "correct",
          cognitive_outcome: "secure",
          correct: true,
          reason: "Coincide con la respuesta canónica o un alias.",
          canonical_answer: "Liubliana",
          explanation: "Capital de Eslovenia.",
          sources: [],
          score_delta: 130,
          next_state: {
            ...baseState,
            status: "completed",
            question: null,
            current_index: 1,
            correct_count: 1,
            secure_count: 1,
          },
        });
      }
      throw new Error(`Solicitud inesperada: ${url}`);
    }),
  );
  const user = userEvent.setup();
  renderWithClient(
    <KnowledgeGame mode="trivia" title="Trivia" description="Prueba" />,
  );
  await user.click(screen.getByRole("button", { name: /Comenzar/ }));
  expect(await screen.findByText("¿Cuál es la capital de Eslovenia?")).toBeVisible();
  await user.type(screen.getByLabelText("Tu respuesta"), "Liubliana");
  await user.click(screen.getByLabelText("Confianza 5"));
  await user.click(screen.getByRole("button", { name: "Comprobar" }));
  expect(await screen.findByText("Conocimiento seguro")).toBeVisible();
  expect(screen.getByText("Liubliana")).toBeVisible();
  expect(screen.getByText("+130 pts")).toBeVisible();
});

test("rosco sends a passed letter to the second round", async () => {
  const roscoState = {
    ...baseState,
    mode: "rosco",
    question: {
      ...baseState.question,
      prompt: "Propiedad de todo o nada",
      letter: "A",
      letter_rule: "starts_with",
    },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: RequestInfo | URL, init?: RequestInit) => {
      const url = String(request);
      if (url.endsWith("/competitive/sessions") && init?.method === "POST") {
        return Response.json(roscoState, { status: 201 });
      }
      if (url.endsWith("/pass") && init?.method === "POST") {
        return Response.json({
          ...roscoState,
          round_number: 2,
          question: { ...roscoState.question, round_number: 2 },
        });
      }
      throw new Error(`Solicitud inesperada: ${url}`);
    }),
  );
  const user = userEvent.setup();
  renderWithClient(
    <KnowledgeGame mode="rosco" title="Rosco" description="Prueba" />,
  );
  await user.click(screen.getByRole("button", { name: /Comenzar/ }));
  expect(await screen.findByText(/Vuelta 1/)).toBeVisible();
  await user.click(screen.getByRole("button", { name: /Pasapalabra/ }));
  expect(await screen.findByText(/Vuelta 2/)).toBeVisible();
});

test("contrast challenge submits a complete mapping", async () => {
  const challengeState = {
    ...baseState,
    mode: "contrast",
    remaining_ms: null,
    question: {
      kind: "challenge",
      key: "contrast_words",
      prompt: "Elegí la palabra correcta.",
      title: "Venal frente a venial",
      category: "vocabulario",
      difficulty: 4,
      position: 1,
      total: 1,
      round_number: 1,
      letter: null,
      letter_rule: null,
      payload: {
        left: [
          { id: "bribable", label: "Que se deja sobornar." },
          { id: "forgivable", label: "Leve o perdonable." },
        ],
        right: [
          { id: "venal", label: "Venal" },
          { id: "venial", label: "Venial" },
        ],
      },
    },
  };
  const fetchMock = vi.fn(
    async (request: RequestInfo | URL, init?: RequestInit) => {
      const url = String(request);
      if (url.endsWith("/competitive/sessions") && init?.method === "POST") {
        return Response.json(challengeState, { status: 201 });
      }
      if (url.endsWith("/answer") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as {
          answer: Record<string, string>;
        };
        expect(body.answer).toEqual({
          bribable: "venal",
          forgivable: "venial",
        });
        return Response.json({
          classification: "correct",
          cognitive_outcome: "secure",
          correct: true,
          reason: "Todas las asociaciones son correctas.",
          canonical_answer: body.answer,
          explanation: "Venal no es venial.",
          sources: [],
          score_delta: 120,
          next_state: { ...challengeState, status: "completed", question: null },
        });
      }
      throw new Error(`Solicitud inesperada: ${url}`);
    },
  );
  vi.stubGlobal("fetch", fetchMock);
  const user = userEvent.setup();
  renderWithClient(<ChallengesPage />);
  await user.click(screen.getByRole("button", { name: /Comenzar desafíos/ }));
  await user.selectOptions(
    await screen.findByLabelText("Asociación para Que se deja sobornar."),
    "venal",
  );
  await user.selectOptions(
    screen.getByLabelText("Asociación para Leve o perdonable."),
    "venial",
  );
  await user.click(screen.getByRole("button", { name: "Comprobar solución" }));
  expect(await screen.findByText("Relación recuperada")).toBeVisible();
});
