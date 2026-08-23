import { KnowledgeGame } from "./KnowledgeGame";

export function TriviaPage() {
  return (
    <KnowledgeGame
      mode="trivia"
      title="Trivia"
      description="Preguntas sin opciones, filtros por categoría y dificultad, reloj opcional y puntuación por velocidad."
    />
  );
}

