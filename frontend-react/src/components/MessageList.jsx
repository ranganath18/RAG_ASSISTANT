
import { useEffect, useRef } from "react";
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  BookOpen,
  CircleStop,
  FileText,
  Timer,
} from "lucide-react";

import CopyButton from "./CopyButton.jsx";
import Markdown from "./Markdown.jsx";
import { intentLabel } from "../lib/intents.js";
import { formatTime } from "../lib/time.js";
import { formatCount, formatDuration, usageBreakdown } from "../lib/tokens.js";

function UserMessage({ message }) {
  return (
    <article className="ciq-user-message">
      <div className={`ciq-user-bubble ${message.failed ? "is-failed" : ""}`}>
        {message.content}
      </div>

      <span className="ciq-message-time">
        {message.failed ? (
          <span className="msg-failed">
            <AlertCircle size={13} /> Not sent
          </span>
        ) : (
          formatTime(message.createdAt)
        )}
      </span>
    </article>
  );
}

function SourceList({ sources }) {
  if (!Array.isArray(sources) || sources.length === 0) return null;

  return (
    <section className="ciq-sources" aria-label="Retrieved sources">
      <div className="ciq-sources-heading">
        <BookOpen size={15} />
        <span>Sources used</span>
        <span className="ciq-source-count">{sources.length}</span>
      </div>

      <div className="ciq-sources-list">
        {sources.map((source, index) => (
          <article
            className="ciq-source-item"
            key={
              source.source_id ||
              source.chunk_id ||
              `${source.document_id || source.filename}-${index}`
            }
          >
            <div className="ciq-source-title">
              <FileText size={14} />
              <span>{source.filename || "Knowledge Base document"}</span>
              {source.page_number != null && (
                <span className="ciq-source-page">
                  Page {source.page_number}
                </span>
              )}
            </div>

            {source.excerpt && (
              <p className="ciq-source-excerpt">{source.excerpt}</p>
            )}
          </article>
        ))}
      </div>
    </section>
  );
}

function AssistantMessage({ message }) {
  const {
    analysis,
    streaming,
    stopped,
    interrupted,
    tokenUsage,
    timing,
  } = message;

  return (
    <article className="ciq-assistant-message">
      <div className={`ciq-assistant-avatar ${streaming ? "is-thinking" : ""}`}>
        <span />
      </div>

      <div className="ciq-assistant-body">
        <div className="ciq-assistant-heading">
          <strong>ContextIQ AI</strong>

          {analysis && (
            <span className="ciq-intent-label">
              {intentLabel(analysis.intent)}
            </span>
          )}

          <span className="ciq-message-time">
            {formatTime(message.createdAt)}
          </span>
        </div>

        {message.content ? (
          <div className={streaming ? "is-streaming" : undefined}>
            <Markdown>{message.content}</Markdown>
          </div>
        ) : (
          <span className="caret-only" aria-label="Writing" />
        )}

        {!streaming && <SourceList sources={message.sources} />}

        {!streaming && (
          <div className="ciq-assistant-actions">
            {message.content && (
              <CopyButton text={message.content} label="Copy" />
            )}

            {(stopped || interrupted) && (
              <span className="msg-note">
                <CircleStop size={13} />
                {stopped ? "Stopped" : "Interrupted"} · not saved
              </span>
            )}

            {(tokenUsage || timing) && (
              <div className="ciq-reply-meta">
                {tokenUsage && (
                  <>
                    <span title={usageBreakdown(tokenUsage)}>
                      <ArrowUp size={12} />
                      {formatCount(tokenUsage.input_tokens, tokenUsage.estimated)} in
                    </span>

                    <span title={usageBreakdown(tokenUsage)}>
                      <ArrowDown size={12} />
                      {formatCount(tokenUsage.output_tokens, tokenUsage.estimated)} out
                    </span>
                  </>
                )}

                {timing && (
                  <span
                    title={`First word after ${formatDuration(
                      timing.firstTokenMs
                    )} · finished in ${formatDuration(timing.totalMs)}`}
                  >
                    <Timer size={12} />
                    {formatDuration(timing.totalMs)}
                  </span>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </article>
  );
}

function ThinkingMessage() {
  return (
    <article className="ciq-assistant-message">
      <div className="ciq-assistant-avatar is-thinking">
        <span />
      </div>

      <div className="ciq-thinking">
        <strong>ContextIQ AI</strong>
        <span>Understanding your message…</span>
      </div>
    </article>
  );
}

export default function MessageList({ messages, waitingForAnalysis }) {
  const endRef = useRef(null);
  const last = messages[messages.length - 1];

  useEffect(() => {
    endRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages.length, waitingForAnalysis]);

  useEffect(() => {
    const scroller = endRef.current?.closest(".chat-scroll");
    if (!scroller) return;

    const distanceFromBottom =
      scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight;

    if (distanceFromBottom < 160) {
      scroller.scrollTop = scroller.scrollHeight;
    }
  }, [last?.content]);

  return (
    <div
      className="ciq-message-list"
      aria-live="polite"
      aria-busy={Boolean(last?.streaming || waitingForAnalysis)}
    >
      {messages.map((message) =>
        message.role === "user" ? (
          <UserMessage key={message.id} message={message} />
        ) : (
          <AssistantMessage key={message.id} message={message} />
        )
      )}

      {waitingForAnalysis && <ThinkingMessage />}

      <div ref={endRef} />
    </div>
  );
}
