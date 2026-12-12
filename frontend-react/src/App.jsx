
import { useEffect } from "react";
import {
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";

import Chat from "./pages/Chat.jsx";
import Documentation from "./pages/Documentation.jsx";
import KnowledgeBase from "./pages/KnowledgeBase.jsx";
import { scrollToSection } from "./lib/scroll.js";
import UploadedDocuments from "./pages/UploadedDocuments.jsx";
function ScrollManager() {
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (hash) {
      requestAnimationFrame(() => {
        scrollToSection(hash.slice(1));
      });
    } else {
      window.scrollTo(0, 0);
    }
  }, [pathname, hash]);

  return null;
}

export default function App() {
  return (
    <>
      <ScrollManager />

      <Routes>
        <Route path="/" element={<Navigate to="/chat" replace />} />

        <Route path="/chat/:sessionId?" element={<Chat />} />

        <Route path="/documentation" element={<Documentation />} />

        {/* Phase 7 pages */}
        <Route path="/knowledge-base" element={<KnowledgeBase />} />

        {/* Existing destinations not implemented yet */}
        <Route path="/chat-history" element={<Navigate to="/chat" replace />} />
        <Route path="/documents" element={<UploadedDocuments />} />
        <Route path="/settings" element={<Navigate to="/chat" replace />} />
        <Route path="/help" element={<Navigate to="/documentation" replace />} />

        <Route path="*" element={<Navigate to="/chat" replace />} />
      </Routes>
    </>
  );
}
