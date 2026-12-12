
import { useState } from "react";
import {
  Compass,
  EyeOff,
  Ghost,
  KeyRound,
  Lightbulb,
  ListChecks,
  MessageSquareText,
  PackageSearch,
  PenLine,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";

const STARTER_POOL = [
  { icon: PenLine, title: "Write for me", prompt: "Write a short, polite email asking for a refund on a late order." },
  { icon: Lightbulb, title: "Explain simply", prompt: "Explain how online card payments are kept secure, in simple words." },
  { icon: ListChecks, title: "Make a checklist", prompt: "Give me a checklist for returning something I bought online." },
  { icon: ShieldCheck, title: "Stay safe", prompt: "How can I tell if a payment message or link is a scam?" },
  { icon: MessageSquareText, title: "Improve my message", prompt: 'Make this sound more professional: "where is my refund, it\'s been 2 weeks"' },
  { icon: Compass, title: "Compare options", prompt: "What's the difference between a refund and a chargeback?" },
  { icon: KeyRound, title: "Fix an account issue", prompt: "I can't log in to my account. What should I try first?" },
  { icon: PackageSearch, title: "Delivery problem", prompt: "My parcel says delivered but I don't have it. What should I do?" },
  { icon: Sparkles, title: "Brainstorm", prompt: "Suggest 5 friendly ways to ask customer support for an update." },
];

function pickStarters(current = []) {
  const shownTitles = new Set(current.map((item) => item.title));
  const fresh = STARTER_POOL.filter((item) => !shownTitles.has(item.title));
  const source = fresh.length >= 3 ? fresh : STARTER_POOL;
  return [...source].sort(() => Math.random() - 0.5).slice(0, 3);
}

const INCOGNITO_FACTS = [
  { icon: EyeOff, title: "Not saved", text: "This chat never reaches the database or your history." },
  { icon: Trash2, title: "Gone when you leave", text: "Refreshing, leaving or turning incognito off deletes it." },
  { icon: Ghost, title: "Still smart", text: "The assistant remembers this chat while it's open." },
];

function BrandMark() {
  return (
    <svg viewBox="0 0 28 28" aria-hidden="true">
      <path d="M9.5 17.5L14 9.5L18.5 17.5" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="14" cy="9.5" r="2.5" fill="#3B82F6" />
      <circle cx="9.5" cy="17.5" r="2.25" fill="#F5F5F7" />
      <circle cx="18.5" cy="17.5" r="2.25" fill="#F5F5F7" />
    </svg>
  );
}

export default function EmptyState({ onPick, disabled, incognito, children }) {
  const [starters, setStarters] = useState(() => pickStarters());

  if (incognito) {
    return (
      <section className="ciq-welcome ciq-welcome-incognito">
        <div className="ciq-welcome-content">
          <div className="ciq-welcome-brand">
            <Ghost size={18} />
            <span>Private conversation</span>
          </div>

          <h1>Nothing here will be saved.</h1>
          <p className="ciq-welcome-description">
            You are chatting in incognito mode.
          </p>

          <div className="ciq-welcome-composer">{children}</div>

          <div className="ciq-starter-grid">
            {INCOGNITO_FACTS.map(({ icon: Icon, title, text }) => (
              <div key={title} className="ciq-starter-card ciq-starter-static">
                <Icon size={19} />
                <strong>{title}</strong>
                <span>{text}</span>
              </div>
            ))}
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="ciq-welcome">
      <div className="ciq-welcome-content">
        <div className="ciq-welcome-intro">
          <div className="ciq-welcome-brand">
            <BrandMark />
            <span>Context-aware AI. Grounded answers. Verifiable sources.</span>
          </div>

          <h1>How can I help you today?</h1>

          <p className="ciq-welcome-description">
            Ask questions, explore ideas, or get answers grounded in your knowledge.
          </p>
        </div>

        <div className="ciq-welcome-composer">{children}</div>

        <div className="ciq-starter-grid">
          {starters.map(({ icon: Icon, title, prompt }) => (
            <button
              key={title}
              type="button"
              className="ciq-starter-card"
              onClick={() => onPick(prompt)}
              disabled={disabled}
            >
              <Icon size={19} />
              <strong>{title}</strong>
              <span>{prompt}</span>
            </button>
          ))}
        </div>

        <button
          type="button"
          className="ciq-shuffle-ideas"
          onClick={() => setStarters((current) => pickStarters(current))}
        >
          <RefreshCw size={14} />
          Show other ideas
        </button>
      </div>
    </section>
  );
}
