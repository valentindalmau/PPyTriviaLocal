import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";

import { QualityPage } from "./QualityPage";

afterEach(() => vi.unstubAllGlobals());

test("shows adaptive recommendations and records a duplicate decision", async () => {
  const resolveRequest = vi.fn();
  const pair = {
    first: {
      id: "one",
      title: "Ada",
      prompt: "¿Primera programadora?",
      canonical_answer: "Ada Lovelace",
      category: "tecnologia",
      difficulty: 3,
      kind: "person",
      volatile: false,
      valid_as_of: null,
    },
    second: {
      id: "two",
      title: "Ada Lovelace",
      prompt: "¿Quién fue la primera programadora?",
      canonical_answer: "Ada Lovelace",
      category: "tecnologia",
      difficulty: 3,
      kind: "person",
      volatile: false,
      valid_as_of: null,
    },
    signals: [{ reason: "answer_category", score: 0.95 }],
    best_score: 0.95,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: RequestInfo | URL, init?: RequestInit) => {
      const url = String(request);
      if (url.endsWith("/quality/overview")) {
        return Response.json({
          estimated_retention: 88,
          mastered_words: 4,
          forgotten_items: 2,
          stale_volatile: [],
          weak_categories: [
            {
              category: "tecnologia",
              attempts: 5,
              accuracy: 60,
              secure_rate: 40,
              priority: 60,
            },
          ],
          difficulty_performance: [],
          weekly_performance: [],
          recommendations: [
            {
              kind: "category",
              title: "tecnologia",
              reason: "Solo 40% de recuperación segura.",
              item_id: null,
              category: "tecnologia",
              priority: 60,
            },
          ],
          relation_count: 3,
          duplicate_count: 1,
        });
      }
      if (url.endsWith("/quality/duplicates/resolve")) {
        resolveRequest(JSON.parse(String(init?.body)));
        return Response.json({ id: "decision" });
      }
      if (url.endsWith("/quality/duplicates")) return Response.json([pair]);
      if (url.endsWith("/settings")) {
        return Response.json({
          desired_retention: 0.9,
          ignore_accents: true,
          ollama_chat_model: null,
          ollama_embedding_model: null,
          volatile_max_age_days: 90,
        });
      }
      return Response.json({});
    }),
  );
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <QualityPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );

  expect(await screen.findByText("88%")).toBeVisible();
  expect(screen.getByText("Solo 40% de recuperación segura.")).toBeVisible();
  await userEvent.click(await screen.findByRole("button", { name: "Crear contraste" }));
  expect(resolveRequest).toHaveBeenCalledWith({
    primary_item_id: "one",
    secondary_item_id: "two",
    action: "contrast",
  });
});
