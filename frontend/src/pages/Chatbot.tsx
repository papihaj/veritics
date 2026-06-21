import { useEffect, useMemo, useRef, useState } from "react";
import { useParams } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { Button } from "@/components/ui/button";
import { PDFViewer, SourceReference } from "@/components/PDFViewer";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useProject } from "@/hooks/useProjects";
import { API_BASE_URL, ChatCitation, getToken, projectsApi } from "@/lib/api";
import { Loader2, Send, Sparkles, User, AlertCircle } from "lucide-react";

const ALL_SECTIONS_LABEL = "All Sections";

const SECTION_OPTIONS = [
  ALL_SECTIONS_LABEL,
  "Program Overview & Corporate",
  "Preclinical/Biology",
  "Nonclinical/Toxicology",
  "CMC",
  "Clinical",
  "Regulatory",
  "Intellectual Property",
  "Legal / Corporate",
  "Manufacturing/CMO/Supply Chain",
  "Commercial/Market",
];

const SUGGESTED_QUESTIONS = [
  "Summarize regulatory timeline",
  "Top commercial risks",
  "Analyze IP portfolio",
  "Key clinical endpoints",
  "Manufacturing risks",
  "Competitive landscape",
];

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: ChatCitation[];
  timestamp: Date;
};

const createMessageId = () => `${Date.now()}-${Math.random().toString(16).slice(2)}`;

const formatTime = (date: Date) =>
  date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });

export default function Chatbot() {
  const { projectId } = useParams<{ projectId: string }>();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;
  const { project, isLoading } = useProject(numericProjectId);

  const [section, setSection] = useState<string>(ALL_SECTIONS_LABEL);
  const [question, setQuestion] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [pdfViewerOpen, setPdfViewerOpen] = useState(false);
  const [pdfUrl, setPdfUrl] = useState<
    string | { url: string; httpHeaders?: Record<string, string> } | null
  >(null);
  const [pdfPage, setPdfPage] = useState(1);
  const [pdfTitle, setPdfTitle] = useState("");
  const [pdfLoading, setPdfLoading] = useState(false);

  const normalizePage = (value?: number | string | null) => {
    if (value === null || value === undefined) return undefined;
    const parsed = typeof value === "number" ? value : parseInt(String(value), 10);
    if (!Number.isFinite(parsed)) return undefined;
    return parsed > 0 ? parsed : 1;
  };

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const canSend = question.trim().length > 0 && !isStreaming;

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Add welcome message on mount
  useEffect(() => {
    if (messages.length === 0 && project) {
      setMessages([
        {
          id: createMessageId(),
          role: "assistant",
          content: `Hello! I'm your Veritics assistant. I can help you analyze documents, extract key data points, identify risks, and provide decision support for your pharma M&A due diligence. What would you like to know about ${project.name}?`,
          timestamp: new Date(),
        },
      ]);
    }
  }, [project]);

  const sendQuestion = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;

    const userMessage: ChatMessage = {
      id: createMessageId(),
      role: "user",
      content: trimmed,
      timestamp: new Date(),
    };

    const assistantId = createMessageId();
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      citations: [],
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMessage, assistantMessage]);
    setQuestion("");
    setIsStreaming(true);
    setStreamError(null);

    try {
      const response = await projectsApi.askQuestion(numericProjectId, {
        question: trimmed,
        section,
      });

      if (!response.body) {
        throw new Error("Streaming response not supported by the browser.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      let assistantContent = "";
      let citations: ChatCitation[] = [];

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const events = buffer.split("\n\n");
        buffer = events.pop() ?? "";

        for (const event of events) {
          const line = event
            .split("\n")
            .map((item) => item.trim())
            .find((item) => item.startsWith("data:"));

          if (!line) continue;

          const payloadText = line.replace(/^data:\s*/, "");
          if (!payloadText) continue;

          let payload: { type: string; content?: string; citations?: ChatCitation[] };
          try {
            payload = JSON.parse(payloadText);
          } catch (error) {
            console.error("Failed to parse chat payload", error);
            continue;
          }

          if (payload.type === "chunk" && payload.content) {
            assistantContent += payload.content;
            setMessages((prev) =>
              prev.map((msg) =>
                msg.id === assistantId ? { ...msg, content: assistantContent } : msg
              )
            );
          }

          if (payload.type === "citations" && payload.citations) {
            citations = payload.citations;
            setMessages((prev) =>
              prev.map((msg) =>
                msg.id === assistantId ? { ...msg, citations } : msg
              )
            );
          }

          if (payload.type === "done") {
            break;
          }
        }
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unable to stream answer.";
      setStreamError(message);
    } finally {
      setIsStreaming(false);
    }
  };

  const handleSend = () => sendQuestion(question);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey && canSend) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleSuggestionClick = (q: string) => {
    sendQuestion(q);
  };

  const handleSourceClick = async (source: string, page?: number | null) => {
    if (!numericProjectId || !source) return;

    setPdfLoading(true);
    setPdfTitle(source);
    setPdfPage(normalizePage(page) || 1);

    try {
      const token = getToken();
      const url = `${API_BASE_URL}/projects/${numericProjectId}/source-file?filename=${encodeURIComponent(
        source
      )}`;
      setPdfUrl({
        url,
        httpHeaders: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      setPdfViewerOpen(true);
    } catch (error) {
      console.error("Failed to get source URL:", error);
      alert(`Could not load PDF: ${source}`);
    } finally {
      setPdfLoading(false);
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen bg-vignette flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <AppLayout projectName={project?.name} projectId={numericProjectId}>
      <PDFViewer
        isOpen={pdfViewerOpen}
        onClose={() => {
          setPdfViewerOpen(false);
          setPdfUrl(null);
        }}
        pdfUrl={pdfUrl}
        initialPage={pdfPage}
        title={pdfTitle}
      />

      {pdfLoading && (
        <div className="fixed inset-0 bg-black/20 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-4 flex items-center gap-3 shadow-lg">
            <Loader2 className="w-5 h-5 animate-spin text-blue-600" />
            <span>Loading document...</span>
          </div>
        </div>
      )}
      <div className="flex gap-10">
        <ProjectSidebar />
        <div className="flex-1 flex flex-col h-[calc(100vh-120px)]">
          {/* Header */}
          <div className="flex items-center justify-between mb-4">
            <div>
              <p className="text-xs uppercase tracking-widest text-muted-foreground">
                Veritics
              </p>
              <h1 className="text-2xl font-semibold">Ask Anything</h1>
            </div>
            <Select value={section} onValueChange={setSection}>
              <SelectTrigger className="w-[220px]">
                <SelectValue placeholder="Choose a diligence section" />
              </SelectTrigger>
              <SelectContent>
                {SECTION_OPTIONS.map((option) => (
                  <SelectItem key={option} value={option}>
                    {option}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* Chat messages area */}
          <div className="flex-1 overflow-y-auto rounded-xl bg-background/40 backdrop-blur-sm p-6 space-y-6 shadow-[0_20px_60px_rgba(15,23,42,0.08)]">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex gap-3 ${
                  message.role === "user" ? "flex-row-reverse" : "flex-row"
                }`}
              >
                {/* Avatar */}
                <div
                  className={`flex-shrink-0 w-9 h-9 rounded-full flex items-center justify-center ${
                    message.role === "assistant"
                      ? "bg-violet-100 text-violet-600"
                      : "bg-blue-100 text-blue-600"
                  }`}
                >
                  {message.role === "assistant" ? (
                    <Sparkles className="w-4 h-4" />
                  ) : (
                    <User className="w-4 h-4" />
                  )}
                </div>

                {/* Message bubble */}
                <div
                  className={`max-w-[75%] ${
                    message.role === "user" ? "items-end" : "items-start"
                  }`}
                >
                    <div
                    className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      message.role === "user"
                        ? "bg-blue-50 text-foreground shadow-[0_8px_22px_rgba(59,130,246,0.12)]"
                        : "bg-white/85 text-foreground shadow-[0_10px_28px_rgba(15,23,42,0.10)]"
                    }`}
                  >
                    {message.content ? (
                      <p className="whitespace-pre-wrap">{message.content}</p>
                    ) : message.role === "assistant" ? (
                      <div className="flex items-center gap-2 text-muted-foreground">
                        <Loader2 className="w-3 h-3 animate-spin" />
                        <span>Thinking...</span>
                      </div>
                    ) : null}

                    {message.role === "assistant" && message.citations?.length ? (
                      <div className="mt-3 pt-3 border-t border-border/30 text-xs text-muted-foreground space-y-1">
                        <p className="font-medium uppercase tracking-wide">Sources</p>
                        {message.citations.map((citation, idx) => (
                          <div key={`${message.id}-cite-${idx}`} className="flex items-center gap-2">
                            {(() => {
                              const pageNumber = normalizePage(citation.page);
                              return citation.source ? (
                                <SourceReference
                                  source={citation.source}
                                  page={pageNumber}
                                  projectId={numericProjectId}
                                  onClick={() =>
                                    handleSourceClick(citation.source!, pageNumber)
                                  }
                                />
                              ) : (
                                <span>Unknown source</span>
                              );
                            })()}
                          </div>
                        ))}
                      </div>
                    ) : null}
                  </div>
                  <p
                    className={`text-[11px] text-muted-foreground/60 mt-1.5 ${
                      message.role === "user" ? "text-right" : "text-left"
                    }`}
                  >
                    {formatTime(message.timestamp)}
                  </p>
                </div>
              </div>
            ))}

            {streamError && (
              <div className="flex items-center gap-2 text-sm text-red-500 bg-red-50 rounded-lg px-4 py-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                {streamError}
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Suggested questions */}
          {!isStreaming && (
            <div className="flex flex-wrap gap-2 mt-3">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  onClick={() => handleSuggestionClick(q)}
                  className="px-3 py-1.5 text-xs rounded-full bg-background/70 text-muted-foreground shadow-[0_6px_16px_rgba(15,23,42,0.08)] hover:bg-primary/5 hover:text-primary transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          {/* Input area */}
          <div className="mt-3">
            <div className="flex items-center gap-2 rounded-xl bg-background/70 backdrop-blur-sm px-4 py-2 shadow-[0_12px_30px_rgba(15,23,42,0.10)]">
              <input
                ref={inputRef}
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask about documents, risks, timelines, or get decision support..."
                className="flex-1 bg-transparent text-sm outline-none placeholder:text-muted-foreground/50"
                disabled={isStreaming}
              />
              <Button
                size="icon"
                onClick={handleSend}
                disabled={!canSend}
                className="rounded-full h-8 w-8 bg-primary hover:bg-primary/90"
              >
                {isStreaming ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Send className="w-4 h-4" />
                )}
              </Button>
            </div>
            <p className="text-[11px] text-muted-foreground/50 mt-2 flex items-center gap-1.5">
              <AlertCircle className="w-3 h-3" />
              AI-generated responses should be verified. Veritics analyzes uploaded documents and may not have access to all information.
            </p>
          </div>
        </div>
      </div>
    </AppLayout>
  );
}
