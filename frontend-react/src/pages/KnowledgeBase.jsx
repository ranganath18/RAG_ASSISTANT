
import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Upload,
  FileText,
  File,
  Trash2,
  RefreshCw,
  Database,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ArrowUpRight,
} from "lucide-react";

import Sidebar from "../components/Sidebar.jsx";
import { api } from "../lib/api.js";
import "../styles/contextiq.css";

const ACCEPTED_TYPES = ".pdf,.docx,.txt";
const MAX_FILE_SIZE = 100 * 1024 * 1024;

function formatSize(bytes = 0) {
  if (!bytes) return "—";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function FileIcon({ filename = "" }) {
  const extension = filename.split(".").pop()?.toLowerCase();

  return (
    <div className="ciq-document-icon">
      <FileText size={20} />
      <span>{extension}</span>
    </div>
  );
}

export default function KnowledgeBase() {
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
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

  const uploadFiles = async (files) => {
    const selectedFiles = Array.from(files || []);
    if (!selectedFiles.length) return;

    setError("");
    setNotice("");

    const invalidFiles = selectedFiles.filter((file) => {
      const extension = file.name.split(".").pop()?.toLowerCase();
      return !["pdf", "docx", "txt"].includes(extension);
    });

    if (invalidFiles.length) {
      setError("Only PDF, DOCX and TXT files are supported.");
      return;
    }

    const oversizedFiles = selectedFiles.filter(
      (file) => file.size > MAX_FILE_SIZE
    );

    if (oversizedFiles.length) {
      setError("Each file must be smaller than 100 MB.");
      return;
    }

    setUploading(true);

    const uploaded = [];
    const failed = [];

    for (const file of selectedFiles) {
      try {
        await api.uploadKnowledgeDocument(file);
        uploaded.push(file.name);
      } catch (err) {
        failed.push(`${file.name}: ${err.message}`);
      }
    }

    await loadDocuments();

    setUploading(false);

    if (failed.length) {
      setError(failed.join(" | "));
    } else {
      setNotice(
        uploaded.length === 1
          ? `${uploaded[0]} uploaded successfully.`
          : `${uploaded.length} documents uploaded successfully.`
      );
    }

    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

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
              <div className="ciq-eyebrow">YOUR KNOWLEDGE WORKSPACE</div>
              <h1>Knowledge Base</h1>
              <p>
                Upload and manage documents that ContextIQ AI can use
                to provide grounded answers.
              </p>
            </div>

            <button
              className="ciq-secondary-button"
              onClick={() => navigate("/chat")}
            >
              Open Chat <ArrowUpRight size={16} />
            </button>
          </header>

          

          <section className="ciq-upload-section">
            <div className="ciq-section-heading">
              <div>
                <h2>Add documents</h2>
                <p>Give your AI access to your own reference material.</p>
              </div>
            </div>

            <div
              className={`ciq-dropzone ${dragging ? "is-dragging" : ""} ${
                uploading ? "is-uploading" : ""
              }`}
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={(event) => {
                event.preventDefault();
                setDragging(false);
              }}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                if (!uploading) uploadFiles(event.dataTransfer.files);
              }}
            >
              <div className="ciq-upload-icon">
                {uploading ? (
                  <Loader2 className="ciq-spin" size={25} />
                ) : (
                  <Upload size={25} />
                )}
              </div>

              <h3>
                {uploading
                  ? "Uploading documents..."
                  : "Drop your documents here"}
              </h3>

              <p>or browse files from your computer</p>

              <button
                className="ciq-primary-button"
                disabled={uploading}
                onClick={() => fileInputRef.current?.click()}
              >
                Browse files
              </button>

              <span className="ciq-upload-hint">
                PDF, DOCX, TXT · Maximum 100 MB per file
              </span>

              <input
                ref={fileInputRef}
                type="file"
                accept={ACCEPTED_TYPES}
                multiple
                hidden
                onChange={(event) => uploadFiles(event.target.files)}
              />
            </div>
          </section>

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

          
        </main>
      </div>
    </div>
  );
}
