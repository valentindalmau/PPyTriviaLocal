import { expect, test } from "@playwright/test";

test("keeps acquired content in review until explicit approval", async ({ page }) => {
  const suffix = Date.now().toString();
  const title = `Fuente controlada E2E ${suffix}`;
  const answer = `respuesta revisada ${suffix}`;

  await page.goto("/generar");
  await expect(page.getByRole("heading", { name: "Generar contenido" })).toBeVisible();

  const manual = page.locator(".manual-form");
  await manual.getByLabel("Título", { exact: true }).fill(title);
  await manual.getByLabel("Pregunta").fill(`¿Cuál es la respuesta revisada ${suffix}?`);
  await manual.getByLabel("Respuesta canónica").fill(answer);
  await manual
    .getByLabel("Explicación o definición breve")
    .fill("Dato breve creado para probar la bandeja local.");
  await manual.getByLabel("Categoría").fill("e2e_adquisicion");
  await manual.getByLabel("URL de la fuente").fill("https://datos.gob.ar/");
  await manual.getByLabel("Título de la fuente").fill("Datos Argentina");
  await manual.getByLabel("Notas de validación").fill("Validación manual E2E.");
  await manual.getByRole("button", { name: "Guardar en revisión" }).click();

  await expect(page.getByText("1 candidatos creados")).toBeVisible();
  await page.getByRole("link", { name: "Revisar ahora" }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await expect(page.getByRole("link", { name: /Manual: Datos Argentina/ })).toBeVisible();
  await page.screenshot({ path: "test-results/generation-review.png", fullPage: true });

  const beforeApproval = await page.request.get(
    `/api/items?q=${encodeURIComponent(title)}`,
  );
  const beforeBody = (await beforeApproval.json()) as { total: number };
  expect(beforeBody.total).toBe(0);

  await page.getByRole("button", { name: "Aprobar y crear tarjeta" }).click();
  await expect(page.getByText("No hay borradores pendientes")).toBeVisible();

  await page.goto("/biblioteca");
  await page.getByLabel("Buscar en la biblioteca").fill(title);
  await expect(page.getByText(title, { exact: true })).toBeVisible();
  await page.screenshot({ path: "test-results/generation-approved.png", fullPage: true });
});
