import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard, GlassIcon, StatusBadge, ProgressBar } from "@/components/ui/GlassCard";
import { 
  Beaker, 
  Target, 
  Activity, 
  TrendingUp,
  FileText,
  AlertTriangle,
  CheckCircle2,
  Microscope,
  Zap,
  Globe,
  Users,
  DollarSign
} from "lucide-react";

const moleculeData = {
  name: "NEX-7042",
  fullName: "Nexavion-7",
  diseaseArea: "Oncology",
  indication: "Non-Small Cell Lung Cancer (NSCLC)",
  mechanism: "Selective EGFR/HER2 dual inhibitor with enhanced CNS penetration",
  stage: "Phase 3",
  stageProgress: 75,
  targetPatients: "2nd line NSCLC with EGFR mutations",
};

const clinicalHighlights = [
  {
    title: "Primary Efficacy",
    value: "68% ORR",
    change: "+12% vs. SOC",
    status: "positive",
  },
  {
    title: "Median PFS",
    value: "14.2 months",
    change: "+4.8 mo vs. control",
    status: "positive",
  },
  {
    title: "CNS Response Rate",
    value: "52%",
    change: "Novel differentiator",
    status: "positive",
  },
  {
    title: "Safety Profile",
    value: "Grade 3+ AEs: 18%",
    change: "Comparable to class",
    status: "neutral",
  },
];

const strategicHighlights = [
  {
    title: "First-in-Class Advantage",
    description: "Only CNS-penetrant EGFR/HER2 dual inhibitor in late-stage development",
    icon: Zap,
    type: "strength",
  },
  {
    title: "Global Market Opportunity",
    description: "Addressable market of ~180K patients annually across US, EU, and Japan",
    icon: Globe,
    type: "opportunity",
  },
  {
    title: "Strong IP Position",
    description: "Composition of matter patents secured through 2038 with no blocking patents",
    icon: Target,
    type: "strength",
  },
  {
    title: "Partnership Potential",
    description: "Co-development opportunities in Asian markets with established players",
    icon: Users,
    type: "opportunity",
  },
  {
    title: "Premium Pricing Support",
    description: "Differentiated efficacy profile supports $12-15K monthly pricing target",
    icon: DollarSign,
    type: "strength",
  },
];

const keyRisks = [
  { text: "Manufacturing scale-up complexity for API synthesis", level: "medium" as const },
  { text: "Competitive landscape with 3 late-stage assets", level: "high" as const },
  { text: "Regulatory pathway clarity in EU pending", level: "warning" as const },
];

const marketPotential = {
  peakSales: "$2.4B",
  addressableMarket: "~180K patients annually (US/EU/JP)",
  competitivePosition: "First-in-class CNS-penetrant dual inhibitor",
  patentProtection: "Composition of matter until 2038",
};

export default function MoleculeOverview() {
  return (
    <AppLayout projectName="Nexavion-7 Acquisition">
      <div className="max-w-6xl space-y-16">
        {/* Hero Glass Panel */}
        <GlassCard className="animate-slide-up" hover={false}>
          <div className="space-y-12">
            {/* Header */}
            <div className="flex flex-col lg:flex-row lg:items-start gap-8">
              <GlassIcon 
                icon={<Beaker className="w-8 h-8" />} 
                variant="primary"
                className="w-20 h-20"
              />
              <div className="flex-1 space-y-4">
                <div>
                  <p className="text-sm font-medium text-primary uppercase tracking-wider mb-2">
                    {moleculeData.diseaseArea}
                  </p>
                  <h1 className="text-hero">{moleculeData.fullName}</h1>
                  <p className="text-2xl text-muted-foreground mt-2">{moleculeData.name}</p>
                </div>
              </div>
              <StatusBadge status="medium">
                {moleculeData.stage}
              </StatusBadge>
            </div>

            {/* Key Details Grid */}
            <div className="grid md:grid-cols-2 gap-10">
              <div className="space-y-6">
                <div className="flex items-start gap-4">
                  <GlassIcon icon={<Target className="w-5 h-5" />} variant="default" />
                  <div>
                    <p className="text-label text-muted-foreground mb-1">Indication</p>
                    <p className="text-lg font-medium">{moleculeData.indication}</p>
                  </div>
                </div>
                <div className="flex items-start gap-4">
                  <GlassIcon icon={<Microscope className="w-5 h-5" />} variant="default" />
                  <div>
                    <p className="text-label text-muted-foreground mb-1">Mechanism of Action</p>
                    <p className="text-lg font-medium">{moleculeData.mechanism}</p>
                  </div>
                </div>
              </div>
              <div className="space-y-6">
                <div className="flex items-start gap-4">
                  <GlassIcon icon={<Activity className="w-5 h-5" />} variant="default" />
                  <div>
                    <p className="text-label text-muted-foreground mb-1">Target Population</p>
                    <p className="text-lg font-medium">{moleculeData.targetPatients}</p>
                  </div>
                </div>
                <div className="space-y-3">
                  <p className="text-label text-muted-foreground">Development Progress</p>
                  <ProgressBar value={moleculeData.stageProgress} showLabel />
                </div>
              </div>
            </div>
          </div>
        </GlassCard>

        {/* Strategic Highlights - NEW SECTION */}
        <div className="space-y-8">
          <h2 className="text-section">Strategic Highlights</h2>
          <GlassCard className="animate-slide-up" hover={false}>
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
              {strategicHighlights.map((item, index) => {
                const Icon = item.icon;
                return (
                  <div 
                    key={index}
                    className="flex items-start gap-4 p-5 rounded-2xl bg-muted/20 hover:bg-muted/30 transition-colors"
                  >
                    <div className={`p-3 rounded-xl ${
                      item.type === "strength" 
                        ? "bg-success/10 text-success" 
                        : "bg-primary/10 text-primary"
                    }`}>
                      <Icon className="w-5 h-5" />
                    </div>
                    <div className="space-y-2">
                      <h4 className="font-semibold">{item.title}</h4>
                      <p className="text-sm text-muted-foreground leading-relaxed">
                        {item.description}
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </GlassCard>
        </div>

        {/* Clinical Highlights */}
        <div className="space-y-8">
          <h2 className="text-section">Clinical Highlights</h2>
          <div className="grid md:grid-cols-2 gap-6">
            {clinicalHighlights.map((item, index) => (
              <GlassCard 
                key={item.title} 
                className="animate-slide-up"
                hover={false}
                style={{ animationDelay: `${index * 100}ms` }}
              >
                <div className="flex items-start justify-between">
                  <div className="space-y-3">
                    <p className="text-label text-muted-foreground">{item.title}</p>
                    <p className="text-4xl font-semibold tracking-tight">{item.value}</p>
                    <div className="flex items-center gap-2">
                      {item.status === "positive" ? (
                        <CheckCircle2 className="w-4 h-4 text-success" />
                      ) : (
                        <Activity className="w-4 h-4 text-muted-foreground" />
                      )}
                      <span className={`text-sm ${item.status === "positive" ? "text-success" : "text-muted-foreground"}`}>
                        {item.change}
                      </span>
                    </div>
                  </div>
                  <TrendingUp className={`w-8 h-8 ${item.status === "positive" ? "text-success" : "text-muted-foreground"}`} />
                </div>
              </GlassCard>
            ))}
          </div>
        </div>

        {/* Market Potential & Risks Side by Side */}
        <div className="grid lg:grid-cols-2 gap-10">
          {/* Market Potential */}
          <GlassCard className="animate-slide-up" hover={false}>
            <div className="space-y-8">
              <div className="flex items-center gap-4">
                <GlassIcon icon={<TrendingUp className="w-5 h-5" />} variant="primary" />
                <h3 className="text-section">Market Potential</h3>
              </div>
              <div className="space-y-6">
                <div className="p-6 rounded-2xl bg-primary/5 border border-primary/10">
                  <p className="text-label text-muted-foreground mb-2">Peak Sales Estimate</p>
                  <p className="text-5xl font-semibold text-primary">{marketPotential.peakSales}</p>
                </div>
                <div className="space-y-4">
                  {[
                    { label: "Addressable Market", value: marketPotential.addressableMarket },
                    { label: "Competitive Position", value: marketPotential.competitivePosition },
                    { label: "Patent Protection", value: marketPotential.patentProtection },
                  ].map((item) => (
                    <div key={item.label} className="flex items-start gap-3">
                      <FileText className="w-4 h-4 text-muted-foreground mt-1 shrink-0" />
                      <div>
                        <p className="text-sm text-muted-foreground">{item.label}</p>
                        <p className="font-medium">{item.value}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </GlassCard>

          {/* Key Risks */}
          <GlassCard className="animate-slide-up" hover={false}>
            <div className="space-y-8">
              <div className="flex items-center gap-4">
                <GlassIcon icon={<AlertTriangle className="w-5 h-5" />} variant="warning" />
                <h3 className="text-section">Key Risks</h3>
              </div>
              <div className="space-y-5">
                {keyRisks.map((risk, index) => (
                  <div 
                    key={index}
                    className="flex items-start gap-4 p-5 rounded-2xl bg-muted/30"
                  >
                    <StatusBadge status={risk.level}>
                      {risk.level === "high" ? "High" : risk.level === "medium" ? "Med" : "Alert"}
                    </StatusBadge>
                    <p className="text-base leading-relaxed">{risk.text}</p>
                  </div>
                ))}
              </div>
              <p className="text-citation">
                Source: Internal diligence analysis, competitive intelligence report Q4 2024
              </p>
            </div>
          </GlassCard>
        </div>
      </div>
    </AppLayout>
  );
}
