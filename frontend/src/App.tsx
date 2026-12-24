import { BrowserRouter, Routes, Route } from "react-router-dom";
import { MainLayout } from "./layouts/MainLayout";
import Studio from "./pages/Studio";
import Library from "./pages/Library";
import Projects from "./pages/Projects";
import ProjectDetail from "./pages/ProjectDetail";

import CloningVoice from "./pages/CloningVoice";
import AutoCaption from "./pages/AutoCaption";
import VideoTranslate from "./pages/VideoTranslate";
import Settings from "./pages/Settings";
import MusicStudio from "./pages/MusicStudio";
import FilmProjects from "./pages/FilmProjects";
import FilmProject from "./pages/FilmProject";
import FilmEpisode from "./pages/FilmEpisode";

import { useAutoCloseOnExit } from "./hooks/useAutoCloseOnExit";
import { GlobalLicenseGuard } from "./components/GlobalLicenseGuard";

export default function App() {
  useAutoCloseOnExit();

  return (
    <GlobalLicenseGuard>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<MainLayout />}>
            <Route index element={<Studio />} />
            <Route path="video-translate" element={<VideoTranslate />} />
            <Route path="library" element={<Library />} />
            <Route path="projects" element={<Projects />} />
            <Route path="projects/:id" element={<ProjectDetail />} />
            <Route path="cloning-voice" element={<CloningVoice />} />
            <Route path="music" element={<MusicStudio />} />
            <Route path="film" element={<FilmProjects />} />
            <Route path="film/:projectId" element={<FilmProject />} />
            <Route path="film/:projectId/:episodeId" element={<FilmEpisode />} />
            <Route path="autocaption" element={<AutoCaption />} />
            <Route path="caption" element={<AutoCaption />} />
            <Route path="settings" element={<Settings />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </GlobalLicenseGuard>
  );
}
