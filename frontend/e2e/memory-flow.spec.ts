import { expect, test } from "@playwright/test";

test("creates knowledge, reviews it and creates a backup", async ({ page, request }) => {
  const suffix = Date.now().toString();
  const title = `Conocimiento E2E ${suffix}`;
  const prompt = `¿Cuál es la respuesta E2E ${suffix}?`;
  const answer = `respuesta ${suffix}`;
  const created = await request.post("/api/items", {
    data: {
      kind: "fact",
      title,
      prompt,
      canonical_answer: answer,
      explanation: "Elemento aislado creado por Playwright.",
      category: "e2e",
      difficulty: 1,
      status: "verified",
      verification_level: "manual",
      aliases: [],
      sources: [],
      tags: ["e2e"],
      create_card: true,
    },
  });
  expect(created.ok()).toBeTruthy();

  await page.goto("/biblioteca");
  await expect(page.getByRole("heading", { name: "Biblioteca" })).toBeVisible();
  await page.getByLabel("Buscar en la biblioteca").fill(title);
  await expect(page.getByText(title, { exact: true })).toBeVisible();

  const dueResponse = await request.get("/api/reviews/due?limit=1");
  const due = (await dueResponse.json()) as Array<{
    front: string;
    item: { canonical_answer: string };
  }>;
  expect(due.length).toBeGreaterThan(0);
  const first = due[0]!;

  await page.goto("/repaso");
  await expect(page.getByText(first.front, { exact: true })).toBeVisible();
  await page.getByLabel("Tu respuesta").fill(first.item.canonical_answer);
  await page.getByRole("button", { name: "Comprobar" }).click();
  await expect(page.getByText("Respuesta correcta")).toBeVisible();
  await page.getByRole("button", { name: /Bien/ }).click();

  await page.goto("/datos");
  await page.getByRole("button", { name: /Crear backup/ }).click();
  await expect(page.getByText("Backup SQLite creado correctamente.")).toBeVisible();
  await expect(page.locator(".backup-row").first()).toBeVisible();

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Lo importante vuelve hoy." })).toBeVisible();
  await page.screenshot({ path: "test-results/dashboard.png", fullPage: true });
});
