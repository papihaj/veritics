import { Toaster } from "@/components/ui/toaster";
import { Toaster as Sonner } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { AuthProvider } from "@/context/AuthContext";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import Index from "./pages/Index";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import MoleculeOverview from "./pages/MoleculeOverview";
import AssetHub from "./pages/AssetHub";
import DiligenceOverview from "./pages/DiligenceOverview";
import DecisionSupport from "./pages/DecisionSupport";
import Chatbot from "./pages/Chatbot";
import MyFiles from "./pages/MyFiles";
import Projects from "./pages/Projects";
import ProjectDetail from "./pages/ProjectDetail";
import NotFound from "./pages/NotFound";

const queryClient = new QueryClient();

const App = () => (
  <QueryClientProvider client={queryClient}>
    <AuthProvider>
      <TooltipProvider>
        <Toaster />
        <Sonner />
        <BrowserRouter>
          <Routes>
            {/* Public routes */}
            <Route path="/login" element={<Login />} />
            <Route path="/signup" element={<Signup />} />

            {/* Protected routes */}
            <Route path="/" element={<ProtectedRoute><Index /></ProtectedRoute>} />
            <Route path="/files" element={<ProtectedRoute><MyFiles /></ProtectedRoute>} />
            <Route path="/projects" element={<ProtectedRoute><Projects /></ProtectedRoute>} />
            <Route path="/projects/:projectId" element={<ProtectedRoute><ProjectDetail /></ProtectedRoute>} />
            <Route path="/projects/:projectId/molecule" element={<ProtectedRoute><MoleculeOverview /></ProtectedRoute>} />
            <Route path="/projects/:projectId/assets" element={<ProtectedRoute><AssetHub /></ProtectedRoute>} />
            <Route path="/projects/:projectId/diligence" element={<ProtectedRoute><DiligenceOverview /></ProtectedRoute>} />
            <Route path="/projects/:projectId/decision-support" element={<ProtectedRoute><DecisionSupport /></ProtectedRoute>} />
            <Route path="/projects/:projectId/chat" element={<ProtectedRoute><Chatbot /></ProtectedRoute>} />

            {/* ADD ALL CUSTOM ROUTES ABOVE THE CATCH-ALL "*" ROUTE */}
            <Route path="*" element={<NotFound />} />
          </Routes>
        </BrowserRouter>
      </TooltipProvider>
    </AuthProvider>
  </QueryClientProvider>
);

export default App;
