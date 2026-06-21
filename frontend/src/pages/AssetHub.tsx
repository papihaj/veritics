import { useParams, useNavigate } from "react-router-dom";
import { AppLayout } from "@/components/layout/AppLayout";
import { ProjectSidebar } from "@/components/layout/ProjectSidebar";
import { Button } from "@/components/ui/button";
import {
  Download,
  FolderOpen,
  Upload,
  Loader2,
  Stethoscope,
  FileText,
  Factory,
  Scale,
  TrendingUp,
  ChevronDown,
  ChevronRight,
  Flag,
  AlertTriangle,
  MessageSquare,
  CheckCircle,
  Clock,
  Shield,
} from "lucide-react";
import {
  useProject,
  useAssets,
  useClinicalHighlights,
  useStrategicHighlights,
  useRisks,
  useKeyFindings,
  useCommentCounts,
} from "@/hooks/useProjects";
import { CommentPanel } from "@/components/CommentPanel";
import { useState } from "react";
import {
  API_BASE_URL,
  AssetSection,
  ClinicalHighlight,
  StrategicHighlight,
  Risk,
  KeyFinding,
  getToken,
} from "@/lib/api";
import { PDFViewer } from "@/components/PDFViewer";

// Types for the UI structure
interface Document {
  id: string;
  fileName: string;
  status: "approved" | "pending_review" | "in_review";
  approver?: {
    initials: string;
    name: string;
  };
}

interface KeyParameter {
  id: string;
  parameter: string;
  value: string;
  sourceReference?: string;
  page?: number;
  regulatoryImplication?: string;
}

interface KeyFindingItem {
  id: string;
  text: string;
  type: "warning" | "alert";
  regulatoryImplication?: string;
}

interface CategoryData {
  category: string;
  icon: React.ReactNode;
  iconBgColor: string;
  iconColor: string;
  documentCount: number;
  gapsCount: number;
  commentsCount: number;
  documents: Document[];
  keyParameters: KeyParameter[];
  keyFindings: KeyFindingItem[];
}

const normalizePage = (value?: number | string | null) => {
  if (value === null || value === undefined) return undefined;
  const parsed = typeof value === "number" ? value : parseInt(String(value), 10);
  if (!Number.isFinite(parsed)) return undefined;
  return parsed > 0 ? parsed : 1;
};

const categoryConfig: Record<
  string,
  { icon: React.ReactNode; iconBgColor: string; iconColor: string }
> = {
  Clinical: {
    icon: <Stethoscope className="w-5 h-5" />,
    iconBgColor: "bg-purple-100",
    iconColor: "text-purple-600",
  },
  Regulatory: {
    icon: <Shield className="w-5 h-5" />,
    iconBgColor: "bg-blue-100",
    iconColor: "text-blue-600",
  },
  "Manufacturing (CMC)": {
    icon: <Factory className="w-5 h-5" />,
    iconBgColor: "bg-amber-100",
    iconColor: "text-amber-600",
  },
  "Manufacturing & CMC": {
    icon: <Factory className="w-5 h-5" />,
    iconBgColor: "bg-amber-100",
    iconColor: "text-amber-600",
  },
  "Intellectual Property": {
    icon: <Scale className="w-5 h-5" />,
    iconBgColor: "bg-cyan-100",
    iconColor: "text-cyan-600",
  },
  Commercial: {
    icon: <TrendingUp className="w-5 h-5" />,
    iconBgColor: "bg-pink-100",
    iconColor: "text-pink-600",
  },
  Strategic: {
    icon: <TrendingUp className="w-5 h-5" />,
    iconBgColor: "bg-green-100",
    iconColor: "text-green-600",
  },
  "Risk Analysis": {
    icon: <AlertTriangle className="w-5 h-5" />,
    iconBgColor: "bg-red-100",
    iconColor: "text-red-600",
  },
  "Competitive Analysis": {
    icon: <TrendingUp className="w-5 h-5" />,
    iconBgColor: "bg-indigo-100",
    iconColor: "text-indigo-600",
  },
};

function StatusBadge({ status }: { status: Document["status"] }) {
  if (status === "approved") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium bg-green-50 text-green-700 border border-green-200">
        <CheckCircle className="w-3 h-3" />
        Approved
      </span>
    );
  }
  if (status === "pending_review") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200">
        <Clock className="w-3 h-3" />
        Pending Review
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium bg-blue-50 text-blue-700 border border-blue-200">
      In Review
    </span>
  );
}

function ApproverCell({ approver }: { approver?: Document["approver"] }) {
  if (!approver) return <span className="text-muted-foreground">—</span>;

  return (
    <div className="flex items-center gap-2">
      <span className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-purple-100 text-purple-700 text-xs font-medium">
        {approver.initials}
      </span>
      <span className="text-sm">{approver.name}</span>
    </div>
  );
}

function CategorySection({
  data,
  isExpanded,
  onToggle,
  onSourceClick,
  onCommentClick,
  onDocumentCommentClick,
}: {
  data: CategoryData;
  isExpanded: boolean;
  onToggle: () => void;
  onSourceClick?: (source: string, page?: number) => void;
  onCommentClick?: (category: string) => void;
  onDocumentCommentClick?: (category: string, fileId: string) => void;
}) {
  const config = categoryConfig[data.category] || {
    icon: <FileText className="w-5 h-5" />,
    iconBgColor: "bg-gray-100",
    iconColor: "text-gray-600",
  };

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
      {/* Header */}
      <button
        onClick={onToggle}
        className="w-full flex items-center justify-between p-4 hover:bg-gray-50 transition-colors"
      >
        <div className="flex items-center gap-3">
          <div
            className={`p-2.5 rounded-lg ${config.iconBgColor} ${config.iconColor}`}
          >
            {config.icon}
          </div>
          <div className="text-left">
            <h3 className="font-semibold text-gray-900">{data.category}</h3>
            <p className="text-sm text-gray-500">
              {data.documentCount} documents
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {data.gapsCount > 0 && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-red-100 text-red-700">
              <Flag className="w-3 h-3" />
              {data.gapsCount} gaps
            </span>
          )}
          <span
            role="button"
            onClick={(e) => {
              e.stopPropagation();
              onCommentClick?.(data.category);
            }}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-gray-100 text-gray-600 hover:bg-blue-100 hover:text-blue-700 transition-colors cursor-pointer"
          >
            <MessageSquare className="w-3 h-3" />
            {data.commentsCount}
          </span>
          {isExpanded ? (
            <ChevronDown className="w-5 h-5 text-gray-400" />
          ) : (
            <ChevronRight className="w-5 h-5 text-gray-400" />
          )}
        </div>
      </button>

      {/* Expanded Content */}
      {isExpanded && (
        <div className="border-t border-gray-200 p-6 space-y-8">
          {/* Documents Section */}
          <div>
            <h4 className="font-semibold text-gray-900 mb-4">Documents</h4>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-500 bg-gray-50">
                      File Name
                    </th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-500 bg-gray-50">
                      Status
                    </th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-500 bg-gray-50">
                      Approver
                    </th>
                    <th className="text-right py-3 px-4 text-sm font-medium text-gray-500 bg-gray-50 w-16">
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.documents.length > 0 ? (
                    data.documents.map((doc) => (
                      <tr
                        key={doc.id}
                        className="border-b border-gray-100 last:border-0"
                      >
                        <td className="py-3 px-4 text-sm text-gray-900">
                          {doc.fileName}
                        </td>
                        <td className="py-3 px-4">
                          <StatusBadge status={doc.status} />
                        </td>
                        <td className="py-3 px-4">
                          <ApproverCell approver={doc.approver} />
                        </td>
                        <td className="py-3 px-4 text-right">
                          <button
                            onClick={() => onDocumentCommentClick?.(data.category, doc.id)}
                            className="inline-flex items-center justify-center w-7 h-7 rounded-md text-gray-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
                            title="Comments"
                          >
                            <MessageSquare className="w-4 h-4" />
                          </button>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td
                        colSpan={4}
                        className="py-6 text-center text-sm text-gray-500"
                      >
                        No documents in this category
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Key Parameters Section */}
          <div>
            <h4 className="font-semibold text-gray-900 mb-4">Key Parameters</h4>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200">
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-500 bg-gray-50">
                      Parameter
                    </th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-500 bg-gray-50">
                      Value
                    </th>
                    <th className="text-left py-3 px-4 text-sm font-medium text-gray-500 bg-gray-50">
                      Source Reference
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.keyParameters.length > 0 ? (
                    data.keyParameters.map((param) => (
                      <tr
                        key={param.id}
                        className="border-b border-gray-100 last:border-0"
                      >
                        <td className="py-3 px-4 text-sm text-gray-900">
                          {param.parameter}
                        </td>
                        <td className="py-3 px-4 text-sm text-gray-700">
                          <div>{param.value}</div>
                          {param.regulatoryImplication && (
                            <div className="mt-1.5 flex items-start gap-1.5 text-xs text-blue-700">
                              <Shield className="w-3.5 h-3.5 text-blue-500 flex-shrink-0 mt-0.5" />
                              <span>
                                <span className="font-semibold">Precedent:</span>{" "}
                                {param.regulatoryImplication}
                              </span>
                            </div>
                          )}
                        </td>
                        <td className="py-3 px-4">
                          {param.sourceReference ? (
                            <button
                              onClick={() =>
                                onSourceClick?.(
                                  param.sourceReference!,
                                  normalizePage(param.page)
                                )
                              }
                              className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium text-blue-700 bg-blue-50 hover:bg-blue-100 rounded-full transition-colors cursor-pointer"
                            >
                              <FileText className="w-3 h-3" />
                              <span className="truncate max-w-[120px]">{param.sourceReference}</span>
                              {normalizePage(param.page) && (
                                <span className="text-blue-500">p.{normalizePage(param.page)}</span>
                              )}
                            </button>
                          ) : (
                            <span className="text-sm text-gray-400">—</span>
                          )}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td
                        colSpan={3}
                        className="py-6 text-center text-sm text-gray-500"
                      >
                        No key parameters extracted yet
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Key Findings Section */}
          <div>
            <h4 className="font-semibold text-gray-900 mb-4">Key Findings</h4>
            {data.keyFindings.length > 0 ? (
              <div className="space-y-3">
                {data.keyFindings.map((finding) => (
                  <div
                    key={finding.id}
                    className={`p-4 rounded-lg ${
                      finding.type === "alert"
                        ? "bg-red-50 border border-red-100"
                        : "bg-amber-50 border border-amber-100"
                    }`}
                  >
                    <div className="flex items-center gap-3">
                      {finding.type === "alert" ? (
                        <AlertTriangle className="w-5 h-5 text-red-500 flex-shrink-0" />
                      ) : (
                        <Flag className="w-5 h-5 text-amber-500 flex-shrink-0" />
                      )}
                      <span
                        className={`text-sm ${
                          finding.type === "alert"
                            ? "text-red-700"
                            : "text-amber-700"
                        }`}
                      >
                        {finding.text}
                      </span>
                    </div>
                    {finding.regulatoryImplication && (
                      <div className="mt-2 ml-8 flex items-start gap-2 p-2.5 bg-white/60 rounded border border-blue-100">
                        <Shield className="w-4 h-4 text-blue-500 flex-shrink-0 mt-0.5" />
                        <span className="text-xs text-blue-800">
                          <span className="font-semibold">Regulatory precedent:</span>{" "}
                          {finding.regulatoryImplication}
                        </span>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-sm text-gray-500 py-4">
                No key findings identified
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// Transform clinical highlights to key parameters and findings
function transformClinicalHighlights(highlights: ClinicalHighlight[]): {
  keyParameters: KeyParameter[];
  keyFindings: KeyFindingItem[];
} {
  const keyParameters: KeyParameter[] = [];
  const keyFindings: KeyFindingItem[] = [];

  highlights.forEach((h, idx) => {
    // Extract key parameters from structured clinical data
    if (h.endpoint || h.result) {
      keyParameters.push({
        id: `clinical-param-${h.id}-endpoint`,
        parameter: h.title || "Primary Endpoint",
        value: h.result || h.endpoint || h.content.substring(0, 100),
        sourceReference: h.source,
        page: h.page,
      });
    }

    if (h.patient_population) {
      keyParameters.push({
        id: `clinical-param-${h.id}-population`,
        parameter: "Patient Population",
        value: h.patient_population,
        sourceReference: h.source,
        page: h.page,
      });
    }

    if (h.statistical_significance) {
      keyParameters.push({
        id: `clinical-param-${h.id}-stats`,
        parameter: "Statistical Significance",
        value: h.statistical_significance,
        sourceReference: h.source,
        page: h.page,
      });
    }

    // If no structured data, add as a key finding
    if (!h.endpoint && !h.result && !h.patient_population) {
      keyFindings.push({
        id: `clinical-finding-${h.id}`,
        text: h.content,
        type: idx % 2 === 0 ? "warning" : "alert",
        regulatoryImplication: h.regulatory_implication || undefined,
      });
    }
  });

  return { keyParameters, keyFindings };
}

// Transform strategic highlights to key parameters and findings
function transformStrategicHighlights(highlights: StrategicHighlight[]): {
  keyParameters: KeyParameter[];
  keyFindings: KeyFindingItem[];
} {
  const keyParameters: KeyParameter[] = [];
  const keyFindings: KeyFindingItem[] = [];

  highlights.forEach((h) => {
    if (h.actionable_insight) {
      keyParameters.push({
        id: `strategic-param-${h.id}`,
        parameter: h.category || "Strategic Insight",
        value: h.actionable_insight,
        sourceReference: h.source,
        page: h.page,
      });
    }

    // Add main content as finding if high importance
    if (h.importance === "High" || h.importance === "high") {
      keyFindings.push({
        id: `strategic-finding-${h.id}`,
        text: h.content,
        type: "warning",
        regulatoryImplication: h.regulatory_implication || undefined,
      });
    }
  });

  return { keyParameters, keyFindings };
}

// Transform risks to key findings
function transformRisks(risks: Risk[]): KeyFindingItem[] {
  return risks.map((r) => ({
    id: `risk-${r.id}`,
    text: r.content,
    type: r.severity === "High" || r.severity === "high" ? "alert" : "warning",
    regulatoryImplication: r.regulatory_implication || undefined,
  }));
}

// Transform general key findings
function transformKeyFindings(findings: KeyFinding[]): KeyFindingItem[] {
  return findings.map((f, idx) => ({
    id: `finding-${f.id}`,
    text: f.content,
    type: idx % 2 === 0 ? "warning" : ("alert" as const),
  }));
}

// Transform asset section items to key parameters and findings
function transformAssetItems(items: AssetSection["items"]): {
  keyParameters: KeyParameter[];
  keyFindings: KeyFindingItem[];
} {
  const keyParameters: KeyParameter[] = [];
  const keyFindings: KeyFindingItem[] = [];

  items.forEach((item) => {
    const content = item.content ?? "";
    const title = item.title ?? "Untitled";
    if (item.importance === "high") {
      keyFindings.push({
        id: `asset-finding-${item.id}`,
        text: item.title || item.content || "Untitled finding",
        type: "warning",
        regulatoryImplication: item.regulatory_implication || undefined,
      });
    } else {
      keyParameters.push({
        id: `asset-param-${item.id}`,
        parameter: title,
        value:
          content.substring(0, 150) + (content.length > 150 ? "..." : ""),
        sourceReference: item.source || undefined,
        page: item.page,
        regulatoryImplication: item.regulatory_implication || undefined,
      });
    }
  });

  return { keyParameters, keyFindings };
}

// Build category data from all sources - show all categories, but only populate data for tagged ones
function buildCategoryData(
  assets: AssetSection[],
  clinicalHighlights: ClinicalHighlight[],
  strategicHighlights: StrategicHighlight[],
  risks: Risk[],
  keyFindings: KeyFinding[],
  projectFiles: { filename: string; status: string; categories?: string[] }[] = [],
  commentCounts: Record<string, number> = {}
): CategoryData[] {
  // Map file tags to UI category names
  const tagToCategoryUI: Record<string, string> = {
    Clinical: "Clinical",
    Regulatory: "Regulatory",
    Manufacturing: "Manufacturing (CMC)",
    IP: "Intellectual Property",
    Commercial: "Commercial",
  };

  // Get the set of categories that have at least one tagged file
  const taggedCategories = new Set<string>();
  const filesByCategory = new Map<string, typeof projectFiles>();

  projectFiles.forEach((file) => {
    if (file.categories && file.categories.length > 0) {
      file.categories.forEach((tag) => {
        const uiCategory = tagToCategoryUI[tag];
        if (uiCategory) {
          taggedCategories.add(uiCategory);
          if (!filesByCategory.has(uiCategory)) {
            filesByCategory.set(uiCategory, []);
          }
          filesByCategory.get(uiCategory)!.push(file);
        }
      });
    }
  });

  // Category name mapping from backend to UI
  const categoryMapping: Record<string, string> = {
    Clinical: "Clinical",
    clinical: "Clinical",
    Regulatory: "Regulatory",
    regulatory: "Regulatory",
    "Manufacturing & CMC": "Manufacturing (CMC)",
    "Manufacturing (CMC)": "Manufacturing (CMC)",
    manufacturing: "Manufacturing (CMC)",
    "Intellectual Property": "Intellectual Property",
    ip: "Intellectual Property",
    Commercial: "Commercial",
    commercial: "Commercial",
    "Competitive Analysis": "Competitive Analysis",
    competitive: "Competitive Analysis",
  };

  // Show ALL categories, but only populate data for tagged ones
  const categoriesToShow = [
    "Regulatory",
    "Clinical",
    "Commercial",
    "Manufacturing (CMC)",
    "Intellectual Property",
    "Competitive Analysis",
  ];

  // Create a map of asset sections by normalized category name
  const assetMap = new Map<string, AssetSection>();
  assets.forEach((section) => {
    const normalizedCategory =
      categoryMapping[section.category] || section.category;
    assetMap.set(normalizedCategory, section);
  });

  // Transform clinical highlights (only if Clinical is tagged)
  const clinicalTransformed = taggedCategories.has("Clinical")
    ? transformClinicalHighlights(clinicalHighlights)
    : { keyParameters: [], keyFindings: [] };

  // Transform strategic highlights (only if Commercial is tagged)
  const strategicTransformed = taggedCategories.has("Commercial")
    ? transformStrategicHighlights(strategicHighlights)
    : { keyParameters: [], keyFindings: [] };

  // Transform risks (only show in categories that are tagged)
  const riskFindings = transformRisks(risks);

  // Transform general key findings - these are shown ONLY in categories that match file tags
  const generalFindings = transformKeyFindings(keyFindings);

  // Build the category data for ALL categories
  return categoriesToShow.map((category) => {
    // Check if this category has any tagged files
    // Competitive Analysis doesn't need file tags — it comes from benchmark data
    const isTagged = taggedCategories.has(category) || category === "Competitive Analysis";

    // Only get asset data if the category is tagged
    const section = isTagged ? assetMap.get(category) : undefined;
    const assetTransformed = section
      ? transformAssetItems(section.items)
      : { keyParameters: [], keyFindings: [] };

    // Get files tagged with this category (empty if not tagged)
    const categoryFiles = isTagged ? (filesByCategory.get(category) || []) : [];

    // Merge data based on category - only if tagged
    let keyParams: KeyParameter[] = [];
    let keyFindingsItems: KeyFindingItem[] = [];

    if (isTagged) {
      if (category === "Clinical") {
        // Clinical section gets clinical highlights + clinical assets + some risks
        keyParams = [
          ...clinicalTransformed.keyParameters,
          ...assetTransformed.keyParameters,
        ];
        keyFindingsItems = [
          ...clinicalTransformed.keyFindings,
          ...assetTransformed.keyFindings,
          // Add clinical-related risks
          ...riskFindings.filter(
            (r) =>
              r.text.toLowerCase().includes("safety") ||
              r.text.toLowerCase().includes("adverse") ||
              r.text.toLowerCase().includes("clinical")
          ),
          // Add general key findings for Clinical category
          ...generalFindings,
        ];
      } else if (category === "Commercial") {
        // Commercial gets strategic highlights + commercial assets
        keyParams = [
          ...strategicTransformed.keyParameters,
          ...assetTransformed.keyParameters,
        ];
        keyFindingsItems = [
          ...strategicTransformed.keyFindings,
          ...assetTransformed.keyFindings,
        ];
      } else {
        // Other categories get their asset data only
        keyParams = assetTransformed.keyParameters;
        keyFindingsItems = assetTransformed.keyFindings;
      }

      // Deduplicate key findings by text
      const seenTexts = new Set<string>();
      keyFindingsItems = keyFindingsItems.filter((f) => {
        const key = f.text.substring(0, 100);
        if (seenTexts.has(key)) return false;
        seenTexts.add(key);
        return true;
      });
    }

    // Create documents from files tagged with this category (empty if not tagged)
    const documents: Document[] = categoryFiles.map((file, idx) => ({
      id: `doc-${category}-${idx}`,
      fileName: file.filename,
      status:
        file.status === "completed"
          ? ("approved" as const)
          : ("pending_review" as const),
      approver:
        file.status === "completed"
          ? {
              initials: "SC",
              name: "System Completed",
            }
          : undefined,
    }));

    // Calculate gaps (key findings that are warnings/alerts)
    const gapsCount = keyFindingsItems.filter(
      (f) => f.type === "warning"
    ).length;

    return {
      category,
      icon: categoryConfig[category]?.icon,
      iconBgColor: categoryConfig[category]?.iconBgColor || "bg-gray-100",
      iconColor: categoryConfig[category]?.iconColor || "text-gray-600",
      documentCount: documents.length,
      gapsCount,
      commentsCount: commentCounts[category] || 0,
      documents,
      keyParameters: keyParams.slice(0, 10), // Limit to 10 parameters
      keyFindings: keyFindingsItems.slice(0, 5), // Limit to 5 findings
    };
  });
}

export default function AssetHub() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const numericProjectId = projectId ? parseInt(projectId, 10) : 0;

  // Fetch all data sources
  const { project, isLoading: projectLoading } = useProject(numericProjectId);
  const { assets, isLoading: assetsLoading } = useAssets(numericProjectId);
  const { clinicalHighlights, isLoading: clinicalLoading } =
    useClinicalHighlights(numericProjectId);
  const { strategicHighlights, isLoading: strategicLoading } =
    useStrategicHighlights(numericProjectId);
  const { risks, isLoading: risksLoading } = useRisks(numericProjectId);
  const { keyFindings, isLoading: findingsLoading } =
    useKeyFindings(numericProjectId);
  const { commentCounts } = useCommentCounts(numericProjectId);

  // Comment panel state
  const [commentPanelOpen, setCommentPanelOpen] = useState(false);
  const [commentCategory, setCommentCategory] = useState("");

  // Track which sections are expanded (first one expanded by default)
  const [expandedSections, setExpandedSections] = useState<Set<string>>(
    new Set(["Regulatory"])
  );

  // PDF Viewer state
  const [pdfViewerOpen, setPdfViewerOpen] = useState(false);
  const [pdfUrl, setPdfUrl] = useState<
    string | { url: string; httpHeaders?: Record<string, string> } | null
  >(null);
  const [pdfPage, setPdfPage] = useState(1);
  const [pdfTitle, setPdfTitle] = useState("");
  const [pdfLoading, setPdfLoading] = useState(false);

  // Handle clicking on a source reference
  const handleSourceClick = async (source: string, page?: number) => {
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
      // Fallback: try to open in new tab if we have a direct URL
      alert(`Could not load PDF: ${source}`);
    } finally {
      setPdfLoading(false);
    }
  };

  const isLoading =
    projectLoading ||
    assetsLoading ||
    clinicalLoading ||
    strategicLoading ||
    risksLoading ||
    findingsLoading;

  const toggleSection = (category: string) => {
    setExpandedSections((prev) => {
      const next = new Set(prev);
      if (next.has(category)) {
        next.delete(category);
      } else {
        next.add(category);
      }
      return next;
    });
  };

  if (isLoading) {
    return (
      <AppLayout projectName="Loading...">
        <div className="flex items-center justify-center py-16">
          <Loader2 className="w-8 h-8 animate-spin text-muted-foreground" />
        </div>
      </AppLayout>
    );
  }

  if (!project) {
    return (
      <AppLayout projectName="Not Found">
        <div className="text-center py-16">
          <h2 className="text-xl font-semibold mb-2">Project not found</h2>
          <Button onClick={() => navigate("/projects")} variant="outline">
            Back to Projects
          </Button>
        </div>
      </AppLayout>
    );
  }

  // Build category data from all sources - only for categories with tagged files
  const categoryData = buildCategoryData(
    assets,
    clinicalHighlights,
    strategicHighlights,
    risks,
    keyFindings,
    project.files?.map((f) => ({
      filename: f.filename,
      status: f.status,
      categories: f.categories,
    })) || [],
    commentCounts
  );

  const totalAssets =
    assets.reduce((sum, section) => sum + section.items.length, 0) +
    clinicalHighlights.length +
    strategicHighlights.length +
    risks.length;

  // Only show empty state if no files at all
  const hasNoData = !project.files || project.files.length === 0;

  return (
    <AppLayout projectName={project.name} projectId={numericProjectId}>
      {/* PDF Viewer Modal */}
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

      {/* Comment Panel */}
      <CommentPanel
        projectId={numericProjectId}
        category={commentCategory}
        open={commentPanelOpen}
        onOpenChange={setCommentPanelOpen}
      />

      {/* Loading overlay for PDF fetch */}
      {pdfLoading && (
        <div className="fixed inset-0 bg-black/20 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg p-4 flex items-center gap-3 shadow-lg">
            <Loader2 className="w-5 h-5 animate-spin text-blue-600" />
            <span>Loading document...</span>
          </div>
        </div>
      )}

      <div className="flex gap-8">
        {/* Left Navigation */}
        <ProjectSidebar />

        {/* Main Content */}
        <div className="flex-1 max-w-5xl space-y-6">
          {/* Header */}
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Asset Hub</h1>
              <p className="text-gray-500 mt-1">
                Comprehensive data repository and team collaboration
              </p>
            </div>
            <Button
              className="bg-blue-600 hover:bg-blue-700 text-white gap-2"
              disabled={hasNoData}
            >
              <Download className="w-4 h-4" />
              Download All Data
            </Button>
          </div>

          {/* Empty State */}
          {hasNoData ? (
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm">
              <div className="flex flex-col items-center justify-center py-16 text-center">
                <FolderOpen className="w-16 h-16 text-gray-300 mb-6" />
                <h2 className="text-xl font-semibold text-gray-900 mb-2">
                  No assets yet
                </h2>
                <p className="text-gray-500 mb-6 max-w-md">
                  Upload documents to start building your asset hub. Tag documents
                  with categories to see them organized here.
                </p>
                <Button
                  className="gap-2 bg-blue-600 hover:bg-blue-700 text-white"
                  onClick={() => navigate(`/projects/${numericProjectId}`)}
                >
                  <Upload className="w-4 h-4" />
                  Upload Documents
                </Button>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              {categoryData.map((data) => (
                <CategorySection
                  key={data.category}
                  data={data}
                  isExpanded={expandedSections.has(data.category)}
                  onToggle={() => toggleSection(data.category)}
                  onSourceClick={handleSourceClick}
                  onCommentClick={(category) => {
                    setCommentCategory(category);
                    setCommentPanelOpen(true);
                  }}
                  onDocumentCommentClick={(category) => {
                    setCommentCategory(category);
                    setCommentPanelOpen(true);
                  }}
                />
              ))}
            </div>
          )}
        </div>
      </div>
    </AppLayout>
  );
}
