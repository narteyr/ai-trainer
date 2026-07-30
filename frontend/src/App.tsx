import { Navigate, Route, Routes } from "react-router-dom";
import { StudioLayout } from "./components/studio/StudioLayout";
import { UploadPage } from "./pages/UploadPage";
import { JobPage } from "./pages/JobPage";
import { ReviewPage } from "./pages/ReviewPage";
import { CoursePage } from "./pages/CoursePage";
import { ReviewAccessPage } from "./pages/ReviewAccessPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  return (
    <div className="app app--studio">
      <Routes>
        <Route element={<StudioLayout />}>
          <Route path="/" element={<UploadPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/job/:jobId" element={<JobPage />} />
        </Route>
        <Route path="/review/:jobId" element={<ReviewPage />} />
        <Route path="/course/:courseId" element={<CoursePage />} />
        <Route path="/review-access/:token" element={<ReviewAccessPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}
