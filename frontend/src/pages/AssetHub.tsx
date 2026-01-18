import { useState } from "react";
import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard, GlassIcon, StatusBadge } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { 
  Download, 
  ChevronDown,
  ChevronRight,
  FileText, 
  FileSpreadsheet,
  FileImage,
  File,
  Folder,
  AlertTriangle, 
  MessageSquare,
  CheckCircle2,
  Clock,
  Flag,
  Beaker,
  Shield,
  Factory,
  Scale,
  BarChart3,
  User,
  ExternalLink,
  Send
} from "lucide-react";
import { cn } from "@/lib/utils";

// File type icons
const getFileIcon = (filename: string) => {
  const ext = filename.split('.').pop()?.toLowerCase();
  switch (ext) {
    case 'pdf':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-red-500/10 text-red-600 text-xs font-bold">PDF</span>;
    case 'xlsx':
    case 'xls':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-green-500/10 text-green-600 text-xs font-bold">XLS</span>;
    case 'docx':
    case 'doc':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-blue-500/10 text-blue-600 text-xs font-bold">DOC</span>;
    case 'pptx':
    case 'ppt':
      return <span className="flex items-center justify-center w-10 h-10 rounded-lg bg-orange-500/10 text-orange-600 text-xs font-bold">PPT</span>;
    case 'jpg':
    case 'png':
    case 'jpeg':
      return <FileImage className="w-5 h-5 text-purple-500" />;
    default:
      return <File className="w-5 h-5 text-muted-foreground" />;
  }
};

interface KeyParameter {
  id: string;
  parameter: string;
  value: string;
  sourceRef: string;
  sourceLink: string;
  validatedBy?: string;
  validatorAvatar?: string;
  hasComments: boolean;
  sourceImage?: string;
}

interface Discussion {
  id: string;
  author: string;
  authorInitials: string;
  timestamp: string;
  question: string;
  answer?: string;
  reference?: string;
}

interface Document {
  name: string;
  type: string;
  status: "approved" | "pending" | "flagged";
  approver?: string;
  date?: string;
}

interface AssetSection {
  id: string;
  title: string;
  icon: React.ReactNode;
  status: "complete" | "in-progress" | "flagged";
  documentsCount: number;
  flagsCount: number;
  gapsCount: number;
  findings: string[];
  documents: Document[];
  keyParameters: KeyParameter[];
  discussions: Discussion[];
}

const sections: AssetSection[] = [
  {
    id: "clinical",
    title: "Clinical Development",
    icon: <Beaker className="w-5 h-5" />,
    status: "in-progress",
    documentsCount: 24,
    flagsCount: 2,
    gapsCount: 1,
    findings: ["Phase 3 interim shows strong ORR", "CNS penetration data compelling", "Safety profile manageable"],
    documents: [
      { name: "Phase 3 Protocol (NEXUS-301).pdf", type: "pdf", status: "approved", approver: "Dr. Chen", date: "Jan 12, 2025" },
      { name: "Interim Efficacy Analysis.xlsx", type: "xlsx", status: "pending", date: "Jan 15, 2025" },
      { name: "Safety Database Summary.pdf", type: "pdf", status: "approved", approver: "Dr. Miller", date: "Jan 10, 2025" },
      { name: "Biomarker Strategy.pptx", type: "pptx", status: "flagged", date: "Jan 8, 2025" },
    ],
    keyParameters: [
      { 
        id: "p1", 
        parameter: "Primary Endpoint", 
        value: "ORR (BICR)", 
        sourceRef: "Protocol v3.2, p.45", 
        sourceLink: "/docs/protocol-v3.2#p45",
        validatedBy: "Dr. Chen",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "p2", 
        parameter: "Sample Size", 
        value: "n=420 (1:1 randomization)", 
        sourceRef: "SAP, Section 6.1", 
        sourceLink: "/docs/sap#s6.1",
        validatedBy: "Dr. Miller",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "p3", 
        parameter: "Interim Analysis", 
        value: "60% events, positive trend", 
        sourceRef: "DMC Report, p.12", 
        sourceLink: "/docs/dmc-report#p12",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "p4", 
        parameter: "Study Duration", 
        value: "36 months follow-up", 
        sourceRef: "Protocol v3.2, p.28", 
        sourceLink: "/docs/protocol-v3.2#p28",
        validatedBy: "Dr. Chen",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
    ],
    discussions: [
      {
        id: "d1",
        author: "Jane Thompson",
        authorInitials: "JT",
        timestamp: "1 day ago",
        question: "What is the status of pediatric development plan?",
        answer: "PIP submitted to EMA under review. US PREA waiver granted for ages <12.",
        reference: "REG-2024-007"
      },
      {
        id: "d2",
        author: "Michael Chen",
        authorInitials: "MC",
        timestamp: "2 days ago",
        question: "How does the CNS response compare to competitors?",
        answer: "52% CNS ORR vs <20% for competitor assets without CNS penetration.",
        reference: "CL-2024-042"
      }
    ]
  },
  {
    id: "regulatory",
    title: "Regulatory Affairs",
    icon: <Shield className="w-5 h-5" />,
    status: "flagged",
    documentsCount: 18,
    flagsCount: 3,
    gapsCount: 2,
    findings: ["FDA breakthrough designation granted", "EU PRIME pending", "Pediatric waiver in discussion"],
    documents: [
      { name: "FDA Pre-NDA Meeting Minutes.pdf", type: "pdf", status: "approved", approver: "J. Thompson", date: "Jan 5, 2025" },
      { name: "Breakthrough Therapy Designation.pdf", type: "pdf", status: "approved", approver: "J. Thompson", date: "Dec 20, 2024" },
      { name: "EU PRIME Application.docx", type: "docx", status: "pending", date: "Jan 14, 2025" },
      { name: "CMC Module 3 Draft.pdf", type: "pdf", status: "flagged", date: "Jan 16, 2025" },
    ],
    keyParameters: [
      { 
        id: "r1", 
        parameter: "Target Filing", 
        value: "Q2 2025 (US), Q3 2025 (EU)", 
        sourceRef: "Regulatory Plan, p.8", 
        sourceLink: "/docs/reg-plan#p8",
        validatedBy: "J. Thompson",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "r2", 
        parameter: "Review Pathway", 
        value: "Priority Review expected", 
        sourceRef: "FDA Guidance 2024", 
        sourceLink: "/docs/fda-guidance",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "r3", 
        parameter: "Pediatric Status", 
        value: "Waiver under discussion", 
        sourceRef: "pPIP Draft, Section 2", 
        sourceLink: "/docs/ppip#s2",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
    ],
    discussions: [
      {
        id: "rd1",
        author: "Sarah Williams",
        authorInitials: "SW",
        timestamp: "3 hours ago",
        question: "What is the timeline for PRIME designation feedback?",
        answer: "EMA response expected within 40 days. Current estimate is early February.",
        reference: "REG-2024-089"
      }
    ]
  },
  {
    id: "manufacturing",
    title: "Manufacturing (CMC)",
    icon: <Factory className="w-5 h-5" />,
    status: "in-progress",
    documentsCount: 31,
    flagsCount: 1,
    gapsCount: 0,
    findings: ["API synthesis route validated", "Scale-up to 500L successful", "Stability data supports 24-mo shelf life"],
    documents: [
      { name: "API Manufacturing Process.pdf", type: "pdf", status: "approved", approver: "R. Gonzalez", date: "Jan 2, 2025" },
      { name: "Drug Product Formulation.pdf", type: "pdf", status: "approved", approver: "R. Gonzalez", date: "Dec 28, 2024" },
      { name: "Stability Study Reports.xlsx", type: "xlsx", status: "approved", approver: "Dr. Patel", date: "Jan 8, 2025" },
      { name: "Tech Transfer Plan.docx", type: "docx", status: "pending", date: "Jan 17, 2025" },
    ],
    keyParameters: [
      { 
        id: "m1", 
        parameter: "API Source", 
        value: "2 qualified manufacturers", 
        sourceRef: "Supply Chain Report", 
        sourceLink: "/docs/supply-chain",
        validatedBy: "R. Gonzalez",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "m2", 
        parameter: "Batch Size", 
        value: "500L (clinical), 2000L (commercial)", 
        sourceRef: "CMC Dossier, p.34", 
        sourceLink: "/docs/cmc#p34",
        validatedBy: "R. Gonzalez",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "m3", 
        parameter: "Shelf Life", 
        value: "24 months (2-8°C)", 
        sourceRef: "Stability Report, Table 4", 
        sourceLink: "/docs/stability#t4",
        validatedBy: "Dr. Patel",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
    ],
    discussions: []
  },
  {
    id: "ip",
    title: "Intellectual Property",
    icon: <Scale className="w-5 h-5" />,
    status: "complete",
    documentsCount: 12,
    flagsCount: 0,
    gapsCount: 0,
    findings: ["Strong composition of matter patents", "Freedom to operate confirmed", "No blocking patents identified"],
    documents: [
      { name: "Patent Portfolio Summary.pdf", type: "pdf", status: "approved", approver: "S. Williams", date: "Dec 15, 2024" },
      { name: "Freedom to Operate Opinion.pdf", type: "pdf", status: "approved", approver: "S. Williams", date: "Dec 18, 2024" },
      { name: "Competitive Patent Landscape.xlsx", type: "xlsx", status: "approved", approver: "Legal Team", date: "Dec 20, 2024" },
    ],
    keyParameters: [
      { 
        id: "i1", 
        parameter: "Core Patents", 
        value: "12 granted, 8 pending", 
        sourceRef: "IP Report, p.5", 
        sourceLink: "/docs/ip-report#p5",
        validatedBy: "S. Williams",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "i2", 
        parameter: "Patent Expiry", 
        value: "2038 (composition)", 
        sourceRef: "Patent Analysis, Table 1", 
        sourceLink: "/docs/patent-analysis#t1",
        validatedBy: "S. Williams",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "i3", 
        parameter: "FTO Status", 
        value: "Clear - no blocking patents", 
        sourceRef: "FTO Opinion, p.22", 
        sourceLink: "/docs/fto#p22",
        validatedBy: "Legal Team",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
    ],
    discussions: []
  },
  {
    id: "commercial",
    title: "Commercial Assessment",
    icon: <BarChart3 className="w-5 h-5" />,
    status: "in-progress",
    documentsCount: 15,
    flagsCount: 1,
    gapsCount: 1,
    findings: ["Peak sales $2.4B projected", "First-mover advantage in CNS-penetrant space", "Payer coverage strategy defined"],
    documents: [
      { name: "Market Assessment Report.pdf", type: "pdf", status: "approved", approver: "A. Rodriguez", date: "Jan 6, 2025" },
      { name: "Competitive Intelligence.xlsx", type: "xlsx", status: "pending", date: "Jan 18, 2025" },
      { name: "Pricing & Reimbursement Strategy.pptx", type: "pptx", status: "approved", approver: "M. Brown", date: "Jan 4, 2025" },
      { name: "Launch Sequencing Plan.docx", type: "docx", status: "pending", date: "Jan 19, 2025" },
    ],
    keyParameters: [
      { 
        id: "c1", 
        parameter: "Peak Sales", 
        value: "$2.4B (Year 6)", 
        sourceRef: "Commercial Model, Exhibit A", 
        sourceLink: "/docs/commercial-model#exA",
        validatedBy: "A. Rodriguez",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "c2", 
        parameter: "Launch Markets", 
        value: "US → EU → Japan", 
        sourceRef: "Launch Plan, p.15", 
        sourceLink: "/docs/launch-plan#p15",
        validatedBy: "M. Brown",
        hasComments: false,
        sourceImage: "/placeholder.svg"
      },
      { 
        id: "c3", 
        parameter: "Pricing Target", 
        value: "$12K-15K/month", 
        sourceRef: "Payer Analysis, Section 4", 
        sourceLink: "/docs/payer-analysis#s4",
        validatedBy: "M. Brown",
        hasComments: true,
        sourceImage: "/placeholder.svg"
      },
    ],
    discussions: [
      {
        id: "cd1",
        author: "Alex Rodriguez",
        authorInitials: "AR",
        timestamp: "5 hours ago",
        question: "What is the expected market share by Year 3?",
        answer: "Projected 28% market share in targeted NSCLC segment with EGFR mutations.",
        reference: "COM-2024-156"
      }
    ]
  },
];

// Parameter Detail Panel Component
function ParameterDetailPanel({ 
  parameter, 
  onClose 
}: { 
  parameter: KeyParameter; 
  onClose: () => void;
}) {
  const [comment, setComment] = useState("");

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 grid grid-cols-2 divide-x divide-border">
        {/* Left: Source Image */}
        <div className="p-6 space-y-4 bg-muted/20">
          <h4 className="font-semibold text-lg">Source Document</h4>
          <p className="text-sm text-muted-foreground">{parameter.sourceRef}</p>
          <div className="aspect-[4/3] rounded-xl bg-white border border-border overflow-hidden">
            <img 
              src={parameter.sourceImage || "/placeholder.svg"} 
              alt="Source document"
              className="w-full h-full object-cover"
            />
          </div>
          <Button variant="outline" className="w-full gap-2">
            <ExternalLink className="w-4 h-4" />
            Open Full Document
          </Button>
        </div>

        {/* Right: Discussion */}
        <div className="p-6 flex flex-col">
          <h4 className="font-semibold text-lg mb-4">Discussion</h4>
          
          <div className="flex-1 space-y-4 overflow-y-auto mb-4">
            {/* Sample discussion */}
            <div className="p-4 rounded-xl bg-muted/30">
              <div className="flex items-center gap-3 mb-2">
                <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center text-primary text-sm font-medium">
                  JT
                </div>
                <div>
                  <p className="font-medium text-sm">Jane Thompson</p>
                  <p className="text-xs text-muted-foreground">2 days ago</p>
                </div>
              </div>
              <p className="text-sm">Is this endpoint aligned with FDA's latest guidance on surrogate endpoints?</p>
            </div>
            
            <div className="p-4 rounded-xl bg-primary/5 border border-primary/10">
              <div className="flex items-center gap-3 mb-2">
                <div className="w-8 h-8 rounded-full bg-success/10 flex items-center justify-center text-success text-sm font-medium">
                  MC
                </div>
                <div>
                  <p className="font-medium text-sm">Michael Chen</p>
                  <p className="text-xs text-muted-foreground">1 day ago</p>
                </div>
              </div>
              <p className="text-sm">Yes, confirmed alignment in Pre-NDA meeting. See FDA minutes section 4.2.</p>
            </div>
          </div>

          <div className="space-y-3 pt-4 border-t border-border">
            <Textarea
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Add a comment or question..."
              className="min-h-[80px] resize-none"
            />
            <Button className="w-full gap-2">
              <Send className="w-4 h-4" />
              Add Comment
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}

// Discussion History Panel Component
function DiscussionHistoryPanel({ 
  discussions,
  sectionTitle 
}: { 
  discussions: Discussion[];
  sectionTitle: string;
}) {
  const [comment, setComment] = useState("");

  return (
    <div className="space-y-6 p-1">
      <div className="flex items-center gap-2">
        {discussions.length > 0 && (
          <>
            <StatusBadge status="high">{discussions.length} gaps</StatusBadge>
            <StatusBadge status="medium">{discussions.length}</StatusBadge>
          </>
        )}
      </div>

      <div className="text-lg font-semibold">Discussion History</div>

      <div className="space-y-6">
        {discussions.map((discussion) => (
          <div key={discussion.id} className="space-y-2">
            <div className="flex items-start gap-3">
              <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center text-primary text-sm font-medium shrink-0">
                {discussion.authorInitials}
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-medium text-sm">{discussion.author}</span>
                  <span className="text-xs text-muted-foreground">{discussion.timestamp}</span>
                </div>
              </div>
            </div>
            <div className="ml-11 space-y-2">
              <p className="font-medium">{discussion.question}</p>
              {discussion.answer && (
                <p className="text-muted-foreground">{discussion.answer}</p>
              )}
              {discussion.reference && (
                <p className="text-primary text-sm">{discussion.reference}</p>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="space-y-3 pt-4">
        <Textarea
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Add a comment or question..."
          className="min-h-[80px] resize-none border-primary/30 focus:border-primary"
        />
        <Button className="w-full gap-2 bg-primary">
          Add Comment
        </Button>
      </div>
    </div>
  );
}

function SectionCard({ section }: { section: AssetSection }) {
  const [isOpen, setIsOpen] = useState(false);
  const [selectedParameter, setSelectedParameter] = useState<KeyParameter | null>(null);

  const statusConfig = {
    complete: { badge: "done" as const, label: "Complete", icon: CheckCircle2 },
    "in-progress": { badge: "medium" as const, label: "In Progress", icon: Clock },
    flagged: { badge: "high" as const, label: "Needs Review", icon: Flag },
  };

  const config = statusConfig[section.status];
  const StatusIcon = config.icon;

  return (
    <Collapsible open={isOpen} onOpenChange={setIsOpen}>
      <GlassCard className="animate-slide-up" hover={false}>
        <CollapsibleTrigger className="w-full">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-5">
              <GlassIcon 
                icon={section.icon} 
                variant={section.status === "flagged" ? "destructive" : section.status === "complete" ? "success" : "primary"} 
              />
              <div className="text-left">
                <h3 className="text-xl font-semibold">{section.title}</h3>
                <p className="text-sm text-muted-foreground mt-1">
                  {section.documentsCount} documents
                </p>
              </div>
            </div>
            <div className="flex items-center gap-4">
              <StatusBadge status={config.badge}>
                <StatusIcon className="w-3.5 h-3.5" />
                {config.label}
              </StatusBadge>
              {section.flagsCount > 0 && (
                <div className="flex items-center gap-1.5 text-destructive">
                  <Flag className="w-4 h-4" />
                  <span className="text-sm font-medium">{section.flagsCount} gaps</span>
                </div>
              )}
              <Sheet>
                <SheetTrigger asChild>
                  <Button 
                    variant="ghost" 
                    size="icon" 
                    className="shrink-0"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <MessageSquare className="w-4 h-4 text-muted-foreground" />
                    {section.discussions.length > 0 && (
                      <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-primary text-[10px] text-primary-foreground flex items-center justify-center">
                        {section.discussions.length}
                      </span>
                    )}
                  </Button>
                </SheetTrigger>
                <SheetContent className="sm:max-w-md">
                  <SheetHeader>
                    <SheetTitle>{section.title}</SheetTitle>
                  </SheetHeader>
                  <div className="mt-6">
                    <DiscussionHistoryPanel 
                      discussions={section.discussions}
                      sectionTitle={section.title}
                    />
                  </div>
                </SheetContent>
              </Sheet>
              <ChevronDown className={cn(
                "w-5 h-5 text-muted-foreground transition-transform duration-200",
                isOpen && "rotate-180"
              )} />
            </div>
          </div>
        </CollapsibleTrigger>

        <CollapsibleContent>
          <div className="mt-10 pt-10 border-t border-border/50 space-y-10">
            {/* Key Findings */}
            <div className="space-y-4">
              <h4 className="text-label text-muted-foreground uppercase tracking-wider">Key Findings</h4>
              <div className="flex flex-wrap gap-3">
                {section.findings.map((finding, i) => (
                  <span 
                    key={i}
                    className="glass-badge bg-primary/5 text-foreground border border-primary/10"
                  >
                    {finding}
                  </span>
                ))}
              </div>
            </div>

            {/* Documents - Dropbox Style */}
            <div className="space-y-4">
              <h4 className="text-label text-muted-foreground uppercase tracking-wider">Documents</h4>
              <div className="border border-border/50 rounded-xl overflow-hidden">
                {/* Header */}
                <div className="flex items-center gap-4 px-4 py-3 bg-muted/20 border-b border-border/50 text-sm font-medium text-muted-foreground">
                  <div className="flex-1">Name</div>
                  <div className="w-28">Status</div>
                  <div className="w-32">Approved by</div>
                  <div className="w-28 text-right">Date</div>
                </div>
                {/* Rows */}
                {section.documents.map((doc, i) => (
                  <div 
                    key={i}
                    className={cn(
                      "flex items-center gap-4 px-4 py-3 hover:bg-muted/20 transition-colors cursor-pointer",
                      i !== section.documents.length - 1 && "border-b border-border/30"
                    )}
                  >
                    <div className="flex items-center gap-3 flex-1 min-w-0">
                      {getFileIcon(doc.name)}
                      <span className="font-medium truncate">{doc.name}</span>
                    </div>
                    <div className="w-28">
                      <StatusBadge 
                        status={doc.status === "approved" ? "done" : doc.status === "pending" ? "medium" : "high"}
                      >
                        {doc.status === "approved" && <CheckCircle2 className="w-3.5 h-3.5" />}
                        {doc.status === "pending" && <Clock className="w-3.5 h-3.5" />}
                        {doc.status === "flagged" && <Flag className="w-3.5 h-3.5" />}
                        {doc.status.charAt(0).toUpperCase() + doc.status.slice(1)}
                      </StatusBadge>
                    </div>
                    <div className="w-32">
                      {doc.approver ? (
                        <div className="flex items-center gap-2 text-sm">
                          <div className="w-6 h-6 rounded-full bg-muted flex items-center justify-center text-xs font-medium">
                            {doc.approver.split(' ').map(n => n[0]).join('')}
                          </div>
                          <span className="text-muted-foreground">{doc.approver}</span>
                        </div>
                      ) : (
                        <span className="text-sm text-muted-foreground/50">—</span>
                      )}
                    </div>
                    <div className="w-28 text-right text-sm text-muted-foreground">
                      {doc.date}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Key Parameters - Table Style with expandable rows */}
            <div className="space-y-4">
              <h4 className="text-label text-muted-foreground uppercase tracking-wider">Key Parameters</h4>
              <div className="border border-border/50 rounded-xl overflow-hidden">
                {/* Header */}
                <div className="grid grid-cols-12 gap-4 px-4 py-3 bg-muted/20 border-b border-border/50 text-sm font-medium text-muted-foreground">
                  <div className="col-span-1"></div>
                  <div className="col-span-3">Parameter</div>
                  <div className="col-span-3">Value</div>
                  <div className="col-span-2">Source Reference</div>
                  <div className="col-span-2">Validated By</div>
                  <div className="col-span-1 text-center">Chat</div>
                </div>
                {/* Rows */}
                {section.keyParameters.map((param, i) => (
                  <Sheet key={param.id}>
                    <SheetTrigger asChild>
                      <div 
                        className={cn(
                          "grid grid-cols-12 gap-4 px-4 py-4 hover:bg-muted/20 transition-colors cursor-pointer items-center",
                          i !== section.keyParameters.length - 1 && "border-b border-border/30"
                        )}
                      >
                        <div className="col-span-1">
                          <ChevronRight className="w-4 h-4 text-muted-foreground" />
                        </div>
                        <div className="col-span-3 font-medium">{param.parameter}</div>
                        <div className="col-span-3">{param.value}</div>
                        <div className="col-span-2">
                          <a 
                            href={param.sourceLink}
                            className="text-primary hover:underline text-sm flex items-center gap-1"
                            onClick={(e) => e.stopPropagation()}
                          >
                            {param.sourceRef}
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        </div>
                        <div className="col-span-2">
                          {param.validatedBy ? (
                            <div className="flex items-center gap-2">
                              <div className="w-6 h-6 rounded-full bg-success/10 flex items-center justify-center text-xs font-medium text-success">
                                {param.validatedBy.split(' ').map(n => n[0]).join('')}
                              </div>
                              <span className="text-sm">{param.validatedBy}</span>
                            </div>
                          ) : (
                            <span className="text-sm text-muted-foreground/50">—</span>
                          )}
                        </div>
                        <div className="col-span-1 flex justify-center">
                          {param.hasComments ? (
                            <div className="relative">
                              <MessageSquare className="w-4 h-4 text-primary" />
                              <span className="absolute -top-1 -right-1 w-2 h-2 rounded-full bg-primary"></span>
                            </div>
                          ) : (
                            <MessageSquare className="w-4 h-4 text-muted-foreground/30" />
                          )}
                        </div>
                      </div>
                    </SheetTrigger>
                    <SheetContent className="sm:max-w-3xl">
                      <SheetHeader>
                        <SheetTitle>{param.parameter}</SheetTitle>
                      </SheetHeader>
                      <div className="mt-6 -mx-6 -mb-6 h-[calc(100vh-120px)]">
                        <ParameterDetailPanel 
                          parameter={param}
                          onClose={() => {}}
                        />
                      </div>
                    </SheetContent>
                  </Sheet>
                ))}
              </div>
            </div>
          </div>
        </CollapsibleContent>
      </GlassCard>
    </Collapsible>
  );
}

export default function AssetHub() {
  return (
    <AppLayout projectName="Nexavion-7 Acquisition">
      <div className="max-w-6xl space-y-12">
        {/* Header */}
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6 animate-slide-up">
          <div>
            <h1 className="text-hero mb-4">Asset Hub</h1>
            <p className="text-body-large text-muted-foreground max-w-2xl">
              Comprehensive documentation and analysis across all diligence workstreams.
              Review findings, flag issues, and collaborate with your team.
            </p>
          </div>
          <Button className="glass-panel h-14 px-8 text-base font-semibold gap-3 hover:shadow-glow">
            <Download className="w-5 h-5" />
            Download All
          </Button>
        </div>

        {/* Sections */}
        <div className="space-y-8">
          {sections.map((section, index) => (
            <div key={section.id} style={{ animationDelay: `${index * 100}ms` }}>
              <SectionCard section={section} />
            </div>
          ))}
        </div>
      </div>
    </AppLayout>
  );
}
