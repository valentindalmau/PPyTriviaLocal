import {
  Archive,
  BarChart3,
  BookOpen,
  BrainCircuit,
  CircleDot,
  ClipboardCheck,
  Database,
  Gauge,
  Gamepad2,
  Menu,
  Settings,
  ScanSearch,
  Sparkles,
  WandSparkles,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Route, Routes } from "react-router-dom";

import { DashboardPage } from "../features/dashboard/DashboardPage";
import { DataPage } from "../features/data/DataPage";
import { AnalyticsPage } from "../features/competitive/AnalyticsPage";
import { ChallengesPage } from "../features/competitive/ChallengesPage";
import { DiagnosticPage } from "../features/competitive/DiagnosticPage";
import { RoscoPage } from "../features/competitive/RoscoPage";
import { TrainingPage } from "../features/competitive/TrainingPage";
import { TriviaPage } from "../features/competitive/TriviaPage";
import { DraftReviewPage } from "../features/generation/DraftReviewPage";
import { GenerationPage } from "../features/generation/GenerationPage";
import { LibraryPage } from "../features/library/LibraryPage";
import { QualityPage } from "../features/quality/QualityPage";
import { ReviewPage } from "../features/review/ReviewPage";
import { SettingsPage } from "../features/settings/SettingsPage";
import { DictionaryPage } from "../features/dictionary/DictionaryPage";

const links = [
  { to: "/", label: "Inicio", icon: Gauge },
  { to: "/repaso", label: "Repaso", icon: BookOpen },
  { to: "/entrenar", label: "Entrenar", icon: Gamepad2 },
  { to: "/trivia", label: "Trivia", icon: BrainCircuit },
  { to: "/diagnostico", label: "Diagnóstico", icon: CircleDot },
  { to: "/analitica", label: "Analítica", icon: BarChart3 },
  { to: "/generar", label: "Generar", icon: WandSparkles },
  { to: "/revision", label: "Revisión", icon: ClipboardCheck },
  { to: "/biblioteca", label: "Biblioteca", icon: Archive },
  { to: "/diccionario", label: "Diccionario", icon: BookOpen },
  { to: "/calidad", label: "Calidad adaptativa", icon: ScanSearch },
  { to: "/datos", label: "Datos y backups", icon: Database },
  { to: "/ajustes", label: "Ajustes", icon: Settings },
];

export function App() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "sidebar--open" : ""}`}>
        <div className="brand">
          <div className="brand__mark">c.</div>
          <div>
            <strong>cultura.local</strong>
            <span>memoria, sin nube</span>
          </div>
          <button
            className="icon-button sidebar__close"
            type="button"
            aria-label="Cerrar menú"
            onClick={() => setMenuOpen(false)}
          >
            <X size={20} />
          </button>
        </div>
        <nav aria-label="Navegación principal">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={() => setMenuOpen(false)}
            >
              <Icon size={19} strokeWidth={1.8} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar__phase">
          <Sparkles size={17} />
          <div>
            <span>Fase activa</span>
            <strong>Sistema completo · 1.0</strong>
          </div>
        </div>
        <p className="sidebar__privacy">
          Todo se guarda en esta computadora. Sin cuenta, telemetría ni nube.
        </p>
      </aside>

      {menuOpen && (
        <button
          className="sidebar-backdrop"
          aria-label="Cerrar menú"
          onClick={() => setMenuOpen(false)}
        />
      )}

      <main className="main">
        <header className="mobile-header">
          <button
            className="icon-button"
            aria-label="Abrir menú"
            onClick={() => setMenuOpen(true)}
          >
            <Menu size={22} />
          </button>
          <strong>cultura.local</strong>
          <span className="status-dot" title="Datos locales" />
        </header>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/repaso" element={<ReviewPage />} />
          <Route path="/entrenar" element={<TrainingPage />} />
          <Route path="/trivia" element={<TriviaPage />} />
          <Route path="/diagnostico" element={<DiagnosticPage />} />
          <Route path="/rosco" element={<RoscoPage />} />
          <Route path="/desafios" element={<ChallengesPage />} />
          <Route path="/analitica" element={<AnalyticsPage />} />
          <Route path="/generar" element={<GenerationPage />} />
          <Route path="/revision" element={<DraftReviewPage />} />
          <Route path="/biblioteca" element={<LibraryPage />} />
          <Route path="/diccionario" element={<DictionaryPage />} />
          <Route path="/calidad" element={<QualityPage />} />
          <Route path="/datos" element={<DataPage />} />
          <Route path="/ajustes" element={<SettingsPage />} />
        </Routes>
      </main>
    </div>
  );
}
