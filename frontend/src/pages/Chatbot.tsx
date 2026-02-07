import { useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { GlassCard } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useProject } from "@/hooks/useProjects";
import { projectsApi, ChatCitation } from "@/lib/api";
import { useToast } from "@/hooks/use-toast";
import { MessageSquare, Loader2 } from "lucide-react";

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

type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: ChatCitation[];
};

const createMessageId = () => `${Date.now()}-${Math.random().toString(16).slice(2)}`;

export default function Chatbot() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;
  const { project, isLoading } = useProject(numericProjectId);
  const { toast } = useToast();

  const [section, setSection] = useState<string>(ALL_SECTIONS_LABEL);
  const [question, setQuestion] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamError, setStreamError] = useState<string | null>(null);

  const hasSection = section.trim().length > 0;
  const canSend = question.trim().length > 0 && !isStreaming;

  const handleSend = async () => {
    const trimmed = question.trim();
    if (!trimmed) {
      return;
    }

    const userMessage: ChatMessage = {
      id: createMessageId(),
      role: "user",
      content: trimmed,
    };

    const assistantId = createMessageId();
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      citations: [],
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

  const headerSubtitle = useMemo(() => {
    if (!hasSection) return "Select a section to scope the answer.";
    return section === ALL_SECTIONS_LABEL
      ? "Searching across all sections."
      : `Scoped to ${section}`;
  }, [hasSection, section]);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-vignette flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <AppLayout projectName={project?.name}>
      <div className="flex gap-10">
        <ProjectSidebar />
        <div className="flex-1 space-y-6">
          <div className="flex items-start justify-between">
            <div>
              <p className="text-xs uppercase tracking-widest text-muted-foreground">
                Diligence Chatbot
              </p>
              <h1 className="text-2xl font-semibold">Ask Anything</h1>
              <p className="text-sm text-muted-foreground mt-1">{headerSubtitle}</p>
            </div>
            <Button variant="outline" onClick={() => navigate(`/projects/${numericProjectId}`)}>
              Back to Project
            </Button>
          </div>

          <GlassCard className="p-5">
            <div className="flex flex-col gap-3">
              <label className="text-sm font-medium text-muted-foreground">Section</label>
              <Select value={section} onValueChange={setSection}>
                <SelectTrigger>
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
          </GlassCard>

          <GlassCard className="p-0 overflow-hidden">
            <div className="p-6 border-b border-border/50 flex items-center gap-3">
              <div className="p-2 rounded-lg bg-primary/10 text-primary">
                <MessageSquare className="w-4 h-4" />
              </div>
              <div>
                <p className="font-medium">Conversation</p>
                <p className="text-xs text-muted-foreground">Answers are grounded with citations.</p>
              </div>
            </div>
            <div className="max-h-[420px] overflow-y-auto p-6 space-y-5">
              {messages.length === 0 ? (
                <div className="text-center text-muted-foreground py-12">
                  <MessageSquare className="w-10 h-10 mx-auto mb-3 opacity-40" />
                  <p>Ask a question about the selected section.</p>
                </div>
              ) : (
                messages.map((message) => (
                  <div
                    key={message.id}
                    className={`rounded-xl border px-4 py-3 text-sm ${
                      message.role === "user"
                        ? "bg-primary/10 border-primary/20"
                        : "bg-secondary/30 border-border/50"
                    }`}
                  >
                    <p className="font-medium mb-1">
                      {message.role === "user" ? "You" : "Assistant"}
                    </p>
                    <p className="whitespace-pre-wrap text-muted-foreground">
                      {message.content || (message.role === "assistant" ? "Thinking..." : "")}
                    </p>
                    {message.role === "assistant" && message.citations?.length ? (
                      <div className="mt-3 text-xs text-muted-foreground space-y-1">
                        <p className="uppercase tracking-wide">Sources</p>
                        {message.citations.map((citation, idx) => (
                          <p key={`${message.id}-cite-${idx}`}>
                            {citation.source || "Unknown source"}
                            {citation.page ? ` • Page ${citation.page}` : ""}
                          </p>
                        ))}
                      </div>
                    ) : null}
                  </div>
                ))
              )}
            </div>
            {streamError && (
              <div className="px-6 pb-4 text-sm text-red-500">{streamError}</div>
            )}
          </GlassCard>

          <GlassCard className="p-5">
            <div className="space-y-3">
              <Textarea
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ask a question about this section..."
                className="min-h-[110px]"
              />
              <div className="flex items-center justify-between">
                <p className="text-xs text-muted-foreground">
                  {section === ALL_SECTIONS_LABEL
                    ? "Searching across all sections."
                    : "Scoped search enabled."}
                </p>
                <Button onClick={handleSend} disabled={!canSend} className="gap-2">
                  {isStreaming ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Sending
                    </>
                  ) : (
                    "Send"
                  )}
                </Button>
              </div>
            </div>
          </GlassCard>
        </div>
      </div>
    </AppLayout>
  );
}
