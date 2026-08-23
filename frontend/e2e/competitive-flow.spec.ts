import { expect, test } from "@playwright/test";

test("completes a timed trivia and exposes its cognitive report", async ({
  page,
  request,
}) => {
  const suffix = Date.now().toString();
  const category = `trivia-e2e-${suffix}`;
  const answer = `respuesta competitiva ${suffix}`;
  const created = await request.post("/api/items", {
    data: {
      kind: "fact",
      title: `Trivia E2E ${suffix}`,
      prompt: `¿Cuál es la respuesta competitiva ${suffix}?`,
      canonical_answer: answer,
      explanation: "Contenido aislado para validar el flujo competitivo.",
      category,
      difficulty: 2,
      status: "verified",
      verification_level: "manual",
      aliases: [],
      sources: [],
      tags: ["e2e", "competitive"],
      create_card: true,
    },
  });
  expect(created.ok()).toBeTruthy();

  await page.goto("/trivia");
  await page.getByLabel("Preguntas").fill("1");
  await page.getByLabel("Categorías").fill(category);
  await page.getByRole("button", { name: "Comenzar" }).click();

  await expect(page.getByText(`¿Cuál es la respuesta competitiva ${suffix}?`)).toBeVisible();
  await page.getByLabel("Tu respuesta").fill(answer);
  await page.getByLabel("Confianza 5").click();
  await page.getByRole("button", { name: "Comprobar" }).click();

  await expect(page.getByText("Conocimiento seguro")).toBeVisible();
  await page.getByRole("button", { name: "Ver informe" }).click();
  await expect(page.getByText("Sesión completada")).toBeVisible();
  await expect(page.getByRole("heading", { name: /puntos/ })).toBeVisible();
  await expect(page.getByText("Recuperación segura")).toBeVisible();
  await page.screenshot({ path: "test-results/competitive-report.png", fullPage: true });
});

test("passes a rosco clue and recovers it in the second round", async ({
  page,
  request,
}) => {
  const suffix = Date.now().toString();
  const category = `rosco-e2e-${suffix}`;
  const answer = `quasar ${suffix}`;
  const created = await request.post("/api/items", {
    data: {
      kind: "vocabulary",
      title: `Rosco E2E ${suffix}`,
      prompt: `Definición aislada del rosco ${suffix}`,
      canonical_answer: answer,
      explanation: "Contenido aislado para validar pasapalabra.",
      category,
      difficulty: 2,
      status: "verified",
      verification_level: "manual",
      aliases: [],
      sources: [],
      tags: ["e2e", "rosco"],
      vocabulary: {
        word: answer,
        definition: `Definición aislada del rosco ${suffix}`,
        starts_with_letter: "Q",
      },
      create_card: true,
    },
  });
  expect(created.ok()).toBeTruthy();

  await page.goto("/rosco");
  await page.getByLabel("Preguntas").fill("1");
  await page.getByLabel("Categorías").fill(category);
  await page.getByLabel("Letras").fill("Q");
  await page.getByRole("button", { name: "Comenzar" }).click();

  await expect(page.getByText("Vuelta 1", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Pasapalabra" }).click();
  await expect(page.getByText("Vuelta 2", { exact: false })).toBeVisible();
  await page.getByLabel("Tu respuesta").fill(answer);
  await page.getByRole("button", { name: "Comprobar" }).click();
  await page.getByRole("button", { name: "Ver informe" }).click();
  await expect(page.getByText("Sesión completada")).toBeVisible();
  await expect(page.getByRole("heading", { name: /puntos/ })).toBeVisible();
});
