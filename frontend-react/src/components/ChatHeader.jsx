
import { useEffect, useState } from "react";
import {
  BarChart3,
  Check,
  Download,
  Ghost,
  Link2,
  Menu,
  PanelLeftOpen,
  Sparkles,
} from "lucide-react";

const STATUS_TITLE = {
  checking: "Connecting…",
  online: "Online",
  offline: "Offline: trying to reconnect",
};

export default function ChatHeader({
  model,
  status,
  sidebarHidden,
  noSidebar = false,
  onShowSidebar,
  onOpenMenu,
  insightsOpen,
  hasNewInsights,
  onToggleInsights,
  shareUrl,
  onExport,
  canExport,
  incognito,
  onToggleIncognito,
  incognitoDisabled,
}) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return undefined;

    const timer = setTimeout(() => setCopied(false), 1600);
    return () => clearTimeout(timer);
  }, [copied]);

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
    } catch {
      // Clipboard may be blocked by the browser.
    }
  };

  return (
    <header className="ciq-chat-header">
      <div className="ciq-header-left">
        {!noSidebar && (
          <button
            type="button"
            className="ciq-header-icon mobile-only"
            onClick={onOpenMenu}
            aria-label="Open menu"
          >
            <Menu size={19} />
          </button>
        )}

        {sidebarHidden && !noSidebar && (
          <button
            type="button"
            className="ciq-header-icon desktop-only"
            onClick={onShowSidebar}
            aria-label="Show sidebar"
            title="Show sidebar"
          >
            <PanelLeftOpen size={19} />
          </button>
        )}

        <div className="ciq-model-chip" title={STATUS_TITLE[status]}>
          <span className="ciq-model-icon">
            <Sparkles size={15} />
          </span>

          <span className="ciq-model-name">
            {model ?? "ContextIQ AI"}
          </span>

          <span className={`status-dot status-${status}`} />
        </div>

        {incognito && (
          <span className="ciq-private-indicator">
            <Ghost size={14} />
            Private session
          </span>
        )}
      </div>

      <div className="ciq-header-actions">
        <button
          type="button"
          className={`ciq-header-action ${incognito ? "is-active" : ""}`}
          onClick={onToggleIncognito}
          disabled={incognitoDisabled}
          aria-pressed={incognito}
          title={
            incognito
              ? "Turn off incognito (this chat will be deleted)"
              : "Incognito: chat without saving history"
          }
        >
          <Ghost size={16} />
          <span className="hide-sm">
            {incognito ? "Exit incognito" : "Incognito"}
          </span>
        </button>

        <button
          type="button"
          className={`ciq-header-icon ${insightsOpen ? "is-active" : ""} ${
            hasNewInsights ? "has-dot" : ""
          }`}
          onClick={onToggleInsights}
          aria-label="Message insights"
          aria-pressed={insightsOpen}
          title="Message insights"
        >
          <BarChart3 size={17} />
        </button>

        <button
          type="button"
          className="ciq-header-icon"
          onClick={copyLink}
          disabled={!shareUrl}
          aria-label="Copy link to this chat"
          title={shareUrl ? "Copy link to this chat" : "Send a message first"}
        >
          {copied ? <Check size={17} /> : <Link2 size={17} />}
        </button>

        <button
          type="button"
          className="ciq-header-action ciq-export-action"
          onClick={onExport}
          disabled={!canExport}
          title="Download as Markdown"
        >
          <Download size={16} />
          <span className="hide-sm">Export chat</span>
        </button>
      </div>
    </header>
  );
}
