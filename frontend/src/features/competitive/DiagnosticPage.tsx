import { KnowledgeGame } from "./KnowledgeGame";

export function DiagnosticPage() {
  return (
    <KnowledgeGame
      mode="diagnostic"
      title="Diagnóstico"
      description="Medí recuperación, confianza y tiempo sin ver la respuesta antes de contestar. Podés pausar y continuar después."
    />
  );
}

