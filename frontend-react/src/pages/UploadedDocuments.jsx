
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  FileText,
  RefreshCw,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ArrowUpRight,
} from "lucide-react";

import Sidebar from "../components/Sidebar.jsx";
import { api } from "../lib/api.js";
import "../styles/contextiq.css";

function getFileType(filename = "") {
  return filename.split(".").pop()?.toUpperCase() || "FILE";
}

export default function UploadedDocuments() {
  const navigate = useNavigate();

  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [deletingId, setDeletingId] = useState(null);

  const loadDocuments = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const items = await api.listKnowledgeDocuments();
      setDocuments(Array.isArray(items) ? items : []);
    } catch (err) {
      setError(err.message || "Unable to load documents.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  const handleDelete = async (document) => {
    const confirmed = window.confirm(
      `Delete "${document.filename}" from your Knowledge Base?`
    );

    if (!confirmed) return;

    setDeletingId(document.document_id);
    setError("");
    setNotice("");

    try {
      await api.deleteKnowledgeDocument(document.document_id);

      setDocuments((current) =>
        current.filter(
          (item) => item.document_id !== document.document_id
        )
      );

      setNotice(`${document.filename} deleted successfully.`);
    } catch (err) {
      setError(err.message || "Unable to delete document.");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="chat-page ciq-knowledge-page">
      <div className="chat-shell">
        <Sidebar navigationOnly />

        <main className="chat-panel ciq-knowledge-panel">
          <header className="ciq-page-header">
            <div>
              <div className="ciq-eyebrow">YOUR DOCUMENT LIBRARY</div>
              <h1>Uploaded Documents</h1>
              <p>
                View and manage documents available to your AI assistant.
              </p>
            </div>

            <button
              className="ciq-secondary-button"
              onClick={() => navigate("/knowledge-base")}
            >
              Add documents <ArrowUpRight size={16} />
            </button>
          </header>

          {error && (
            <div className="ciq-alert ciq-alert-error">
              <AlertCircle size={18} />
              <span>{error}</span>
            </div>
          )}

          {notice && (
            <div className="ciq-alert ciq-alert-success">
              <CheckCircle2 size={18} />
              <span>{notice}</span>
            </div>
          )}

          <section className="ciq-documents-section">
            <div className="ciq-section-heading ciq-documents-heading">
              <div>
                <h2>Your documents</h2>
                <p>
                  {documents.length}{" "}
                  {documents.length === 1 ? "document" : "documents"} stored
                </p>
              </div>

              <button
                className="ciq-icon-button"
                title="Refresh documents"
                onClick={loadDocuments}
                disabled={loading || deletingId !== null}
              >
                <RefreshCw
                  size={17}
                  className={loading ? "ciq-spin" : ""}
                />
              </button>
            </div>

            {loading ? (
              <div className="ciq-empty-documents">
                <Loader2 className="ciq-spin" size={24} />
                <p>Loading documents...</p>
              </div>
            ) : documents.length === 0 ? (
              <div className="ciq-empty-documents">
                <FileText size={28} />
                <h3>No documents uploaded</h3>
                <p>
                  Upload a document to start asking questions about your
                  own content.
                </p>
                <button
                  className="ciq-primary-button"
                  onClick={() => navigate("/knowledge-base")}
                >
                  Upload documents
                </button>
              </div>
            ) : (
              <div className="ciq-document-list">
                {documents.map((document) => (
                  <article
                    className="ciq-document-row"
                    key={document.document_id}
                  >
                    <div className="ciq-document-icon">
                      <FileText size={20} />
                      <span>{getFileType(document.filename)}</span>
                    </div>

                    <div className="ciq-document-details">
                      <strong title={document.filename}>
                        {document.filename}
                      </strong>
                      <span>{getFileType(document.filename)} document</span>
                    </div>

                    <div className="ciq-document-status">
                      <CheckCircle2 size={15} />
                      <span>{document.status || "indexed"}</span>
                    </div>

                    <button
                      className="ciq-delete-button"
                      title={`Delete ${document.filename}`}
                      disabled={deletingId === document.document_id}
                      onClick={() => handleDelete(document)}
                    >
                      {deletingId === document.document_id ? (
                        <Loader2 className="ciq-spin" size={17} />
                      ) : (
                        <Trash2 size={17} />
                      )}
                    </button>
                  </article>
                ))}
              </div>
            )}

            <p className="ciq-library-footnote">
              Documents remain available until you delete them.
              Deleting a document removes it from future knowledge retrieval.
            </p>
          </section>
        </main>
      </div>
    </div>
  );
}
