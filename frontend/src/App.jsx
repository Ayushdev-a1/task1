import "./App.css";
import useChatSocket from "./hooks/useChatSocket";
import ChatBox from "./components/ChatBox";
import MicController from "./components/MicController";
import {
  Activity,
  ArrowUpRight,
  Bot,
  CalendarClock,
  Check,
  ChevronRight,
  CircleHelp,
  Command,
  Database,
  FileSearch,
  Gauge,
  ListChecks,
  Menu,
  MessageSquareText,
  Plus,
  Radar,
  Search,
  Send,
  Settings2,
  ShieldCheck,
  Siren,
  Sparkles,
  Terminal,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

const metrics = [
  { label: "Time saved", value: "60%", detail: "workflow automation", tone: "green" },
  { label: "Intent accuracy", value: "89%", detail: "classifier confidence", tone: "amber" },
  { label: "Action modules", value: "06", detail: "ready to route", tone: "red" },
];

const modules = [
  { label: "Log Management", icon: Database, status: "Ready", tone: "green" },
  { label: "Alert Triage", icon: Siren, status: "Routing", tone: "blue" },
  { label: "Threat Lookups", icon: Search, status: "Ready", tone: "green" },
  { label: "Scheduling", icon: CalendarClock, status: "Queued", tone: "amber" },
  { label: "Playbooks", icon: ListChecks, status: "Mapped", tone: "purple" },
  { label: "Profile RAG", icon: Radar, status: "Indexed", tone: "cyan" },
];

const incidents = [
  { id: "INC-1042", title: "Suspicious authentication burst", priority: "High", score: "92" },
  { id: "INC-1038", title: "New outbound domain lookup", priority: "Medium", score: "67" },
  { id: "INC-1031", title: "Endpoint policy drift", priority: "Low", score: "31" },
];

const suggestions = [
  "Triage a suspicious PowerShell alert",
  "Explain the project architecture",
  "Find the threat lookup workflow",
  "Summarize the available action modules",
];

function App() {
  const {
    messages,
    streamingText,
    assistantSpeaking,
    sendText,
    interrupt,
    connectionStatus,
  } = useChatSocket();

  const [inputValue, setInputValue] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [copied, setCopied] = useState(false);

  const isConnected = connectionStatus === "connected";
  const isConnecting = connectionStatus === "connecting";
  const hasConversation = messages.length > 0 || Boolean(streamingText);

  useEffect(() => {
    const onKeyDown = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        document.querySelector(".composer-input")?.focus();
      }
      if (event.key === "Escape") {
        setSidebarOpen(false);
        setShowHelp(false);
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const currentStatus = useMemo(() => {
    if (assistantSpeaking) return { label: "Assistant working", tone: "active" };
    if (isConnected) return { label: "System online", tone: "online" };
    if (isConnecting) return { label: "Connecting", tone: "connecting" };
    return { label: "Reconnecting", tone: "offline" };
  }, [assistantSpeaking, isConnected, isConnecting]);

  const handleSend = () => {
    const text = inputValue.trim();
    if (!text || !isConnected) return;
    const sent = sendText(text);
    if (sent !== false) setInputValue("");
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      handleSend();
    }
  };

  const handleSuggestion = (text) => {
    if (!isConnected) return;
    sendText(text);
    setSidebarOpen(false);
  };

  const clearConversation = () => {
    interrupt();
    window.dispatchEvent(new CustomEvent("soc:clear-chat"));
  };

  const copyConversation = async () => {
    const transcript = messages
      .map((message) => `${message.role === "user" ? "Analyst" : "SOC Assistant"}: ${message.text}`)
      .join("\n\n");
    if (!transcript) return;
    try {
      await navigator.clipboard.writeText(transcript);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      // Clipboard access can be unavailable in non-secure local contexts.
    }
  };

  return (
    <main className="app-shell">
      <div className={`sidebar-backdrop ${sidebarOpen ? "visible" : ""}`} onClick={() => setSidebarOpen(false)} />

      <aside className={`soc-sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="sidebar-top">
          <div className="brand-lockup">
            <div className="brand-mark"><ShieldCheck size={21} strokeWidth={2.4} /></div>
            <div className="brand-copy">
              <div className="brand-name">Sentinel<span>AI</span></div>
              <div className="brand-subtitle">SOC Copilot</div>
            </div>
          </div>
          <button className="icon-button mobile-close" onClick={() => setSidebarOpen(false)} aria-label="Close sidebar">
            <X size={18} />
          </button>
        </div>

        <button className="new-chat-button" onClick={clearConversation}>
          <Plus size={18} />
          <span>New investigation</span>
          <span className="shortcut">⌘ K</span>
        </button>

        <div className="sidebar-scroll">
          <section className="side-section">
            <div className="side-title"><Gauge size={14} /><span>Performance</span></div>
            <div className="metric-stack">
              {metrics.map((metric) => (
                <div className="metric-card" key={metric.label}>
                  <div className="metric-icon"><Activity size={14} /></div>
                  <div className="metric-copy">
                    <span>{metric.label}</span>
                    <small>{metric.detail}</small>
                  </div>
                  <strong className={metric.tone}>{metric.value}</strong>
                </div>
              ))}
            </div>
          </section>

          <section className="side-section">
            <div className="side-title"><Command size={14} /><span>Action modules</span><span className="count-pill">6</span></div>
            <div className="module-list">
              {modules.map(({ label, icon: Icon, status, tone }) => (
                <button className="module-row" key={label} onClick={() => handleSuggestion(`Show me what the ${label} module can do.`)}>
                  <span className={`module-icon ${tone}`}><Icon size={15} /></span>
                  <span className="module-label">{label}</span>
                  <span className={`status-dot ${tone}`} title={status} />
                  <ChevronRight size={14} className="row-arrow" />
                </button>
              ))}
            </div>
          </section>
        </div>

        <div className="sidebar-footer">
          <div className="security-note">
            <div className="security-icon"><Check size={14} /></div>
            <div><strong>Local session secured</strong><span>API key protected · encrypted WS</span></div>
          </div>
          <div className="profile-row">
            <div className="avatar">AA</div>
            <div className="profile-copy"><strong>Security Analyst</strong><span>Workspace</span></div>
            <Settings2 size={16} />
          </div>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button mobile-menu" onClick={() => setSidebarOpen(true)} aria-label="Open sidebar"><Menu size={20} /></button>
            <div>
              <div className="breadcrumb"><span>SOC Workspace</span><ChevronRight size={13} /><span>Investigation Console</span></div>
              <h1>Analyst Triage Console</h1>
            </div>
          </div>
          <div className="topbar-actions">
            <div className={`connection-pill ${currentStatus.tone}`}>
              <span className="connection-dot" />
              {currentStatus.label}
            </div>
            <button className="icon-button" onClick={() => setShowHelp((value) => !value)} aria-label="Keyboard shortcuts"><CircleHelp size={18} /></button>
            {showHelp && (
              <div className="help-popover">
                <strong>Quick controls</strong>
                <span><kbd>⌘ K</kbd> Focus composer</span>
                <span><kbd>Enter</kbd> Send query</span>
                <span><kbd>Esc</kbd> Close panels</span>
              </div>
            )}
          </div>
        </header>

        <div className="workspace-body">
          <section className="queue-panel panel">
            <div className="panel-heading">
              <div><div className="heading-icon danger"><Siren size={15} /></div><div><span className="eyebrow">Live queue</span><h2>Active incidents</h2></div></div>
              <span className="live-badge"><span /> LIVE</span>
            </div>
            <div className="queue-list">
              {incidents.map((incident) => (
                <button className="incident-card" key={incident.id} onClick={() => handleSuggestion(`Help me triage ${incident.id}: ${incident.title}.`)}>
                  <div className="incident-top"><span>{incident.id}</span><span className={`priority ${incident.priority.toLowerCase()}`}>{incident.priority}</span></div>
                  <p>{incident.title}</p>
                  <div className="incident-meta"><span>Risk score</span><strong>{incident.score}</strong><div className="score-bar"><span style={{ width: `${incident.score}%` }} /></div></div>
                </button>
              ))}
            </div>
            <button className="queue-footer" onClick={() => handleSuggestion("Show me the active incident queue and explain what I should triage first.")}>
              <span>Review queue with assistant</span><ArrowUpRight size={15} />
            </button>
          </section>

          <section className="chat-console panel">
            <div className="chat-header">
              <div className="assistant-identity">
                <div className="assistant-orb"><Sparkles size={18} /></div>
                <div><span className="eyebrow">Intent-classified assistant</span><h2>Security Query Router</h2></div>
              </div>
              <div className="chat-tools">
                {hasConversation && <button className="tool-button" onClick={copyConversation} title="Copy conversation">{copied ? <Check size={15} /> : <FileSearch size={15} />}<span>{copied ? "Copied" : "Copy"}</span></button>}
                <button className="tool-button" onClick={clearConversation} title="Start a new investigation"><Plus size={15} /><span>New</span></button>
              </div>
            </div>

            <ChatBox messages={messages} streamingText={streamingText} assistantLabel="SOC Assistant" />

            {!hasConversation && (
              <div className="welcome-panel">
                <div className="welcome-icon"><Bot size={25} /></div>
                <h3>What are we investigating?</h3>
                <p>Ask about alerts, logs, indicators, playbooks, schedules, or the project architecture.</p>
                <div className="suggestion-grid">
                  {suggestions.map((suggestion) => (
                    <button key={suggestion} onClick={() => handleSuggestion(suggestion)}>{suggestion}<ArrowUpRight size={14} /></button>
                  ))}
                </div>
              </div>
            )}

            <div className="composer-area">
              <div className="composer-hint"><span><Terminal size={12} /> Natural language command</span><span>Shift + Enter for newline</span></div>
              <div className="composer">
                <MicController interrupt={interrupt} onText={(text) => sendText(text)} disabled={!isConnected} />
                <textarea
                  className="composer-input"
                  value={inputValue}
                  onChange={(event) => setInputValue(event.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={isConnected ? "Ask Sentinel AI to investigate an alert..." : "Waiting for the assistant connection..."}
                  rows={1}
                  disabled={!isConnected}
                />
                <button onClick={handleSend} disabled={!inputValue.trim() || !isConnected} className="send-button" aria-label="Send security query">
                  <Send size={17} />
                </button>
              </div>
              <div className="composer-footer"><span><MessageSquareText size={12} /> Responses stream in real time</span><span className="model-chip"><Bot size={12} /> RAG + LLM</span></div>
            </div>
          </section>
        </div>

        <footer className="workspace-footer">
          <span>Python · NLP · LLM APIs · React.js</span>
          <span className="footer-divider" />
          <span>Built for secure analyst workflows</span>
          <span className="footer-spacer" />
          <span className="footer-status"><span className="connection-dot" /> WebSocket {isConnected ? "connected" : "reconnecting"}</span>
        </footer>
      </section>
    </main>
  );
}

export default App;
