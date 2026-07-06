import { Navigate, Route, Routes } from "react-router-dom";
import { UploadPage } from "./pages/UploadPage";
import { JobPage } from "./pages/JobPage";
import { ReviewPage } from "./pages/ReviewPage";

export default function App() {
  return (
    <div className="app">
      <nav className="topbar">
        <span className="brand">AI Training Platform</span>
        <span className="brand-tag">POC</span>
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<UploadPage />} />
          <Route path="/job/:jobId" element={<JobPage />} />
          <Route path="/review/:jobId" element={<ReviewPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
