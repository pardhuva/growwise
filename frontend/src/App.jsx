import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Navbar from "./components/Navbar";
import { ProtectedRoute, PublicOnlyRoute } from "./components/ProtectedRoute";
import ScrollToTop from "./components/ScrollToTop";
import { AuthProvider } from "./context/AuthProvider";
import AssessmentResultPage from "./pages/AssessmentResultPage";
import AssessmentStartPage from "./pages/AssessmentStartPage";
import AssessmentTakePage from "./pages/AssessmentTakePage";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import OpportunityCreatePage from "./pages/OpportunityCreatePage";
import OpportunityDetailPage from "./pages/OpportunityDetailPage";
import OpportunityEditPage from "./pages/OpportunityEditPage";
import OpportunityListPage from "./pages/OpportunityListPage";
import ProfilePage from "./pages/ProfilePage";
import ProgressPage from "./pages/ProgressPage";
import RegisterPage from "./pages/RegisterPage";
import ResumePage from "./pages/ResumePage";
import WorkspacePage from "./pages/WorkspacePage";
import "./App.css";

export function AppRoutes() {
  return (
    <>
      <ScrollToTop />
      <Navbar />
      <Routes>
        <Route element={<PublicOnlyRoute />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>

        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/progress" element={<ProgressPage />} />
          <Route path="/opportunities" element={<OpportunityListPage />} />
          <Route path="/opportunities/new" element={<OpportunityCreatePage />} />
          <Route path="/opportunities/:id" element={<OpportunityDetailPage />} />
          <Route path="/opportunities/:id/edit" element={<OpportunityEditPage />} />
          <Route path="/workspace/:id?" element={<WorkspacePage />} />
          <Route path="/resume/:id?" element={<ResumePage />} />
          <Route path="/assessments/new" element={<AssessmentStartPage />} />
          <Route path="/assessments/:id" element={<AssessmentTakePage />} />
          <Route
            path="/assessments/:id/results"
            element={<AssessmentResultPage />}
          />
        </Route>

        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
