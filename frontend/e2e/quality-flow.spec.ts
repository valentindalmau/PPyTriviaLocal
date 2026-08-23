import { expect, test } from "@playwright/test";

test("blocks stale facts and resolves a duplicate manually", async ({ page }) => {
  const suffix = Date.now().toString();
  const answer = `Ada E2E ${suffix}`;
  const base = {
    kind: "person",
    canonical_answer: answer,
    explanation: "Prueba de calidad local.",
    category: `quality_${suffix}`,
    difficulty: 3,
    status: "verified",
    verification_level: "manual",
    sources: [
      {
        provider: "E2E",
        url: `https://example.com/quality/${suffix}`,
        title: "Fuente E2E",
      },
    ],
  };
  await page.request.post("/api/items", {
    data: {
      ...base,
      title: `Calidad A ${suffix}`,
      prompt: `¿Quién es A ${suffix}?`,
    },
  });
  await page.request.post("/api/items", {
    data: {
      ...base,
      title: `Calidad B ${suffix}`,
      prompt: `¿Quién es B ${suffix}?`,
      sources: [
        {
          provider: "E2E",
          url: `https://example.com/quality/${suffix}/two`,
          title: "Fuente E2E dos",
        },
      ],
    },
  });

  await page.goto("/calidad");
  await expect(page.getByRole("heading", { name: "Calidad y memoria" })).toBeVisible();
  const duplicate = page
    .locator(".duplicate-list > article")
    .filter({ hasText: `Calidad A ${suffix}` });
  await expect(duplicate).toContainText(`Calidad B ${suffix}`);
  await duplicate.getByRole("button", { name: "Conservar ambos" }).click();
  await expect(duplicate).toHaveCount(0);
});
