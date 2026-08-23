import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

import { ItemForm } from "./ItemForm";

test("creates a verified manual knowledge payload", async () => {
  const user = userEvent.setup();
  const submit = vi.fn();
  render(<ItemForm onSubmit={submit} busy={false} />);

  await user.type(screen.getByLabelText("Título"), "Capital de Eslovenia");
  await user.type(
    screen.getByLabelText("Pregunta"),
    "¿Cuál es la capital de Eslovenia?",
  );
  await user.type(screen.getByLabelText("Respuesta canónica"), "Liubliana");
  await user.type(screen.getByLabelText("Categoría"), "geografia");
  await user.type(screen.getByLabelText("Aliases"), "Ljubljana");
  await user.click(screen.getByRole("button", { name: "Guardar conocimiento" }));

  expect(submit).toHaveBeenCalledWith(
    expect.objectContaining({
      title: "Capital de Eslovenia",
      canonical_answer: "Liubliana",
      status: "verified",
      verification_level: "manual",
      aliases: [{ alias: "Ljubljana", is_preferred: false }],
    }),
  );
});

test("keeps unverified knowledge out of active memory", async () => {
  const user = userEvent.setup();
  const submit = vi.fn();
  render(<ItemForm onSubmit={submit} busy={false} />);

  await user.type(screen.getByLabelText("Título"), "Borrador");
  await user.type(screen.getByLabelText("Pregunta"), "¿Pregunta?");
  await user.type(screen.getByLabelText("Respuesta canónica"), "Respuesta");
  await user.type(screen.getByLabelText("Categoría"), "prueba");
  await user.click(screen.getByLabelText(/Validé este dato manualmente/));
  await user.click(screen.getByRole("button", { name: "Guardar conocimiento" }));

  expect(submit).toHaveBeenCalledWith(
    expect.objectContaining({
      status: "needs_review",
      verification_level: "unverified",
    }),
  );
});

