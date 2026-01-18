import { useState } from "react";
import { AppLayout } from "@/components/layout/AppLayout";
import { GlassCard, GlassIcon, StatusBadge } from "@/components/ui/GlassCard";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Slider } from "@/components/ui/slider";
import {
  AlertTriangle,
  Activity,
  TrendingUp,
  Send,
  Sparkles,
  FileText,
  ChevronRight,
  Calculator,
  MessageSquare,
  Clock
} from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  Legend
} from "recharts";

const overallMetrics = {
  riskScore: 6.2,
  riskLevel: "Medium",
  completeness: 78,
  regulatoryReadiness: 72,
  clinicalViability: 85,
  commercialPotential: 88,
};

const keyInsights = [
  {
    title: "Strong Clinical Profile",
    description: "Phase 3 interim shows 68% ORR with manageable safety. CNS penetration is a key differentiator.",
    type: "positive",
    source: "Clinical Assessment, Section 4.2",
  },
  {
    title: "Manufacturing Scale-Up Risk",
    description: "API synthesis complexity requires careful tech transfer. Two manufacturers qualified but capacity constrained.",
    type: "warning",
    source: "CMC Report, Section 7.1",
  },
  {
    title: "Competitive Dynamics",
    description: "Three competing assets in late-stage development. First-mover advantage critical for market positioning.",
    type: "neutral",
    source: "Commercial Intelligence, Q4 2024",
  },
  {
    title: "IP Position Secure",
    description: "Composition of matter patents through 2038. No blocking patents identified. Freedom to operate confirmed.",
    type: "positive",
    source: "IP Due Diligence Report",
  },
];

const teamQuestions = [
  {
    id: "q1",
    author: "Jane Thompson",
    authorInitials: "JT",
    question: "What are the main competitive threats to NEX-7042?",
    answer: "Three late-stage competitors are in development: (1) AZN-4521 (Phase 3, similar MOA but no CNS data), (2) MRK-8810 (Phase 2b, different target), and (3) BMY-2290 (Phase 3, broader indication).",
    citations: ["Competitive Intelligence Report p.12", "Market Assessment Section 3.4"],
    timestamp: "2 hours ago"
  },
  {
    id: "q2",
    author: "Michael Chen",
    authorInitials: "MC",
    question: "What is the expected regulatory pathway timeline?",
    answer: "Priority Review expected given Breakthrough designation. US filing Q2 2025, approval expected Q4 2025. EU filing Q3 2025 with potential approval Q2 2026.",
    citations: ["Regulatory Strategy p.8", "FDA Meeting Minutes"],
    timestamp: "Yesterday"
  },
  {
    id: "q3",
    author: "Sarah Williams",
    authorInitials: "SW",
    question: "How does CNS penetration compare to standard of care?",
    answer: "NEX-7042 demonstrates 52% CNS response rate compared to <20% for current EGFR inhibitors. This is a major differentiator for patients with brain metastases.",
    citations: ["Phase 3 Interim Analysis", "CNS Sub-study Report"],
    timestamp: "2 days ago"
  }
];

// Generate POS chart data with confidence intervals
const generatePOSChartData = (basePOS: number) => {
  const stages = [
    { name: "Phase 3\nStart", month: 0 },
    { name: "Interim\nAnalysis", month: 12 },
    { name: "Primary\nEndpoint", month: 24 },
    { name: "Filing", month: 30 },
    { name: "Approval", month: 36 },
    { name: "Launch", month: 42 },
    { name: "Commercial\nSuccess", month: 60 },
  ];

  // Competitor data
  const competitors = {
    "AZN-4521": stages.map((s, i) => ({ 
      value: Math.max(10, basePOS - 15 - (i * 2) + Math.random() * 5) 
    })),
    "MRK-8810": stages.map((s, i) => ({ 
      value: Math.max(10, basePOS - 25 - (i * 3) + Math.random() * 5) 
    })),
    "BMY-2290": stages.map((s, i) => ({ 
      value: Math.max(10, basePOS - 20 - (i * 1.5) + Math.random() * 5) 
    })),
  };

  return stages.map((stage, index) => {
    const progressFactor = index / (stages.length - 1);
    const pos = basePOS * (0.6 + progressFactor * 0.4);
    const upperBound = Math.min(100, pos * 1.10);
    const lowerBound = pos * 0.90;

    return {
      name: stage.name,
      month: stage.month,
      pos: Math.round(pos),
      upperBound: Math.round(upperBound),
      lowerBound: Math.round(lowerBound),
      confidenceRange: [Math.round(lowerBound), Math.round(upperBound)],
      "AZN-4521": Math.round(competitors["AZN-4521"][index].value),
      "MRK-8810": Math.round(competitors["MRK-8810"][index].value),
      "BMY-2290": Math.round(competitors["BMY-2290"][index].value),
    };
  });
};

// Custom pattern for diagonal lines
const DiagonalPattern = () => (
  <defs>
    <pattern id="diagonalLines" patternUnits="userSpaceOnUse" width="8" height="8">
      <path d="M-2,2 l4,-4 M0,8 l8,-8 M6,10 l4,-4" 
        style={{ stroke: 'hsl(221, 83%, 53%)', strokeWidth: 2, opacity: 0.4 }} 
      />
    </pattern>
    <linearGradient id="posGradient" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stopColor="hsl(221, 83%, 53%)" stopOpacity={0.3}/>
      <stop offset="100%" stopColor="hsl(221, 83%, 53%)" stopOpacity={0.05}/>
    </linearGradient>
  </defs>
);

function MetricCircle({ value, label, sublabel, variant = "primary" }: { 
  value: number; 
  label: string; 
  sublabel?: string;
  variant?: "primary" | "success" | "warning" | "destructive" 
}) {
  const circumference = 2 * Math.PI * 52;
  const strokeDashoffset = circumference - (value / 100) * circumference;
  
  const colorMap = {
    primary: "stroke-primary",
    success: "stroke-success",
    warning: "stroke-warning",
    destructive: "stroke-destructive",
  };

  return (
    <div className="flex flex-col items-center gap-4">
      <div className="relative w-32 h-32">
        <svg className="w-32 h-32 -rotate-90" viewBox="0 0 120 120">
          <circle
            cx="60"
            cy="60"
            r="52"
            fill="none"
            stroke="currentColor"
            strokeWidth="8"
            className="text-muted/50"
          />
          <circle
            cx="60"
            cy="60"
            r="52"
            fill="none"
            strokeWidth="8"
            strokeLinecap="round"
            className={colorMap[variant]}
            style={{
              strokeDasharray: circumference,
              strokeDashoffset,
              transition: "stroke-dashoffset 1s ease-out",
              filter: "drop-shadow(0 0 8px hsl(var(--primary) / 0.3))",
            }}
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="text-3xl font-semibold">{value}%</span>
        </div>
      </div>
      <div className="text-center">
        <p className="font-medium">{label}</p>
        {sublabel && <p className="text-sm text-muted-foreground">{sublabel}</p>}
      </div>
    </div>
  );
}

export default function DiligenceOverview() {
  const [question, setQuestion] = useState("");
  const [posInputs, setPosInputs] = useState({
    phaseSuccess: 65,
    regulatoryApproval: 85,
    commercialSuccess: 70,
  });

  const calculatedPOS = Math.round(
    (posInputs.phaseSuccess / 100) * 
    (posInputs.regulatoryApproval / 100) * 
    (posInputs.commercialSuccess / 100) * 100
  );

  const chartData = generatePOSChartData(calculatedPOS);

  return (
    <AppLayout projectName="Nexavion-7 Acquisition">
      <div className="max-w-7xl space-y-12">
        {/* Key Insights - Full Width at Top */}
        <GlassCard className="animate-slide-up" hover={false}>
          <div className="space-y-8">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <GlassIcon icon={<Sparkles className="w-5 h-5" />} variant="primary" />
                <h2 className="text-section">Key Insights</h2>
              </div>
              <div className="flex items-center gap-4">
                <StatusBadge status="medium">
                  {overallMetrics.riskLevel} Risk
                </StatusBadge>
                <div className="text-right">
                  <p className="text-3xl font-semibold">{overallMetrics.riskScore}</p>
                  <p className="text-xs text-muted-foreground">Risk Score</p>
                </div>
              </div>
            </div>
            <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-6">
              {keyInsights.map((insight, index) => (
                <div 
                  key={index}
                  className="p-5 rounded-2xl bg-muted/30 space-y-3 hover:bg-muted/40 transition-colors"
                >
                  <div className="flex items-start justify-between gap-3">
                    <h4 className="font-semibold">{insight.title}</h4>
                    {insight.type === "positive" && (
                      <Activity className="w-5 h-5 text-success shrink-0" />
                    )}
                    {insight.type === "warning" && (
                      <AlertTriangle className="w-5 h-5 text-warning shrink-0" />
                    )}
                    {insight.type === "neutral" && (
                      <TrendingUp className="w-5 h-5 text-info shrink-0" />
                    )}
                  </div>
                  <p className="text-sm text-muted-foreground leading-relaxed">
                    {insight.description}
                  </p>
                  <p className="text-citation flex items-center gap-2">
                    <FileText className="w-3 h-3" />
                    {insight.source}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </GlassCard>

        {/* Probability of Success Modeling */}
        <GlassCard className="animate-slide-up" hover={false}>
          <div className="space-y-8">
            <div className="flex items-center gap-4">
              <GlassIcon icon={<Calculator className="w-5 h-5" />} variant="primary" />
              <div>
                <h2 className="text-section">Probability of Commercialization</h2>
                <p className="text-muted-foreground mt-1">Bayesian probability model with ±10% confidence intervals vs. competitors</p>
              </div>
            </div>

            {/* Chart with Diagonal Lines Pattern */}
            <div className="h-[400px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 20, right: 30, left: 0, bottom: 20 }}>
                  <DiagonalPattern />
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" opacity={0.5} />
                  <XAxis 
                    dataKey="name" 
                    tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }}
                    tickLine={false}
                    axisLine={{ stroke: 'hsl(var(--border))' }}
                  />
                  <YAxis 
                    tick={{ fontSize: 12, fill: 'hsl(var(--muted-foreground))' }}
                    tickLine={false}
                    axisLine={{ stroke: 'hsl(var(--border))' }}
                    domain={[0, 100]}
                    tickFormatter={(value) => `${value}%`}
                  />
                  <Tooltip 
                    content={({ active, payload, label }) => {
                      if (active && payload && payload.length) {
                        return (
                          <div className="glass-panel p-4 shadow-lg border border-border/50">
                            <p className="font-semibold mb-2">{label}</p>
                            {payload.map((entry: any, index: number) => (
                              <p key={index} className="text-sm" style={{ color: entry.color }}>
                                {entry.name}: {entry.value}%
                              </p>
                            ))}
                          </div>
                        );
                      }
                      return null;
                    }}
                  />
                  <Legend 
                    wrapperStyle={{ paddingTop: 20 }}
                    iconType="line"
                  />
                  
                  {/* Confidence interval area with diagonal pattern */}
                  <Area
                    type="monotone"
                    dataKey="upperBound"
                    stroke="none"
                    fill="url(#posGradient)"
                    fillOpacity={1}
                    name="Upper Bound (+10%)"
                  />
                  <Area
                    type="monotone"
                    dataKey="lowerBound"
                    stroke="none"
                    fill="white"
                    fillOpacity={1}
                    name="Lower Bound (-10%)"
                  />
                  
                  {/* Main POS line with diagonal pattern fill */}
                  <Area
                    type="monotone"
                    dataKey="pos"
                    stroke="hsl(221, 83%, 53%)"
                    strokeWidth={3}
                    fill="url(#diagonalLines)"
                    fillOpacity={1}
                    name="NEX-7042"
                  />
                  
                  {/* Competitor lines */}
                  <Area
                    type="monotone"
                    dataKey="AZN-4521"
                    stroke="hsl(var(--muted-foreground))"
                    strokeWidth={2}
                    strokeDasharray="5 5"
                    fill="none"
                    name="AZN-4521"
                  />
                  <Area
                    type="monotone"
                    dataKey="MRK-8810"
                    stroke="hsl(var(--muted-foreground))"
                    strokeWidth={2}
                    strokeDasharray="3 3"
                    fill="none"
                    name="MRK-8810"
                    opacity={0.7}
                  />
                  <Area
                    type="monotone"
                    dataKey="BMY-2290"
                    stroke="hsl(var(--muted-foreground))"
                    strokeWidth={2}
                    strokeDasharray="8 4"
                    fill="none"
                    name="BMY-2290"
                    opacity={0.5}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            {/* Sliders and Result */}
            <div className="grid lg:grid-cols-4 gap-8 pt-4 border-t border-border/50">
              {/* Inputs */}
              <div className="lg:col-span-3 space-y-8">
                <div className="grid md:grid-cols-3 gap-8">
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium text-sm">Phase 3 Success</p>
                        <p className="text-xs text-muted-foreground">Based on interim data</p>
                      </div>
                      <span className="text-xl font-semibold text-primary">{posInputs.phaseSuccess}%</span>
                    </div>
                    <Slider
                      value={[posInputs.phaseSuccess]}
                      onValueChange={([v]) => setPosInputs(p => ({ ...p, phaseSuccess: v }))}
                      max={100}
                      step={5}
                      className="py-2"
                    />
                  </div>

                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium text-sm">Regulatory Approval</p>
                        <p className="text-xs text-muted-foreground">Breakthrough status</p>
                      </div>
                      <span className="text-xl font-semibold text-primary">{posInputs.regulatoryApproval}%</span>
                    </div>
                    <Slider
                      value={[posInputs.regulatoryApproval]}
                      onValueChange={([v]) => setPosInputs(p => ({ ...p, regulatoryApproval: v }))}
                      max={100}
                      step={5}
                      className="py-2"
                    />
                  </div>

                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <div>
                        <p className="font-medium text-sm">Commercial Success</p>
                        <p className="text-xs text-muted-foreground">Market & competition</p>
                      </div>
                      <span className="text-xl font-semibold text-primary">{posInputs.commercialSuccess}%</span>
                    </div>
                    <Slider
                      value={[posInputs.commercialSuccess]}
                      onValueChange={([v]) => setPosInputs(p => ({ ...p, commercialSuccess: v }))}
                      max={100}
                      step={5}
                      className="py-2"
                    />
                  </div>
                </div>
              </div>

              {/* Result */}
              <div className="flex flex-col items-center justify-center p-6 rounded-2xl bg-primary/5 border border-primary/10">
                <p className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">
                  Composite POS
                </p>
                <div className="text-5xl font-semibold text-primary mb-1">
                  {calculatedPOS}%
                </div>
                <p className="text-xs text-muted-foreground text-center">
                  Probability of commercialization
                </p>
              </div>
            </div>
          </div>
        </GlassCard>

        {/* Ask Questions & Team Questions */}
        <div className="grid lg:grid-cols-2 gap-8">
          {/* Ask Questions */}
          <GlassCard className="animate-slide-up" hover={false}>
            <div className="space-y-6">
              <div className="flex items-center gap-4">
                <GlassIcon icon={<Sparkles className="w-5 h-5" />} variant="primary" />
                <h2 className="text-section">Ask Questions</h2>
              </div>
              
              <div className="space-y-4">
                <Textarea
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask about risks, competitive dynamics, regulatory pathway..."
                  className="min-h-[120px] resize-none border-border/50 focus:border-primary/50"
                />
                <Button className="w-full h-12 gap-2">
                  <Send className="w-4 h-4" />
                  Ask Diligence AI
                </Button>
              </div>

              <div className="p-4 rounded-xl bg-muted/30">
                <p className="text-sm text-muted-foreground">
                  <strong>Suggested questions:</strong>
                </p>
                <ul className="mt-2 space-y-2 text-sm">
                  <li className="flex items-start gap-2 text-primary cursor-pointer hover:underline">
                    <ChevronRight className="w-4 h-4 mt-0.5 shrink-0" />
                    What are the key risks for Phase 3 completion?
                  </li>
                  <li className="flex items-start gap-2 text-primary cursor-pointer hover:underline">
                    <ChevronRight className="w-4 h-4 mt-0.5 shrink-0" />
                    How does the safety profile compare to competitors?
                  </li>
                  <li className="flex items-start gap-2 text-primary cursor-pointer hover:underline">
                    <ChevronRight className="w-4 h-4 mt-0.5 shrink-0" />
                    What is the expected market share by Year 3?
                  </li>
                </ul>
              </div>
            </div>
          </GlassCard>

          {/* Team Questions */}
          <GlassCard className="animate-slide-up" hover={false}>
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <GlassIcon icon={<MessageSquare className="w-5 h-5" />} variant="primary" />
                  <h2 className="text-section">Team Questions</h2>
                </div>
                <StatusBadge status="medium">
                  {teamQuestions.length} questions
                </StatusBadge>
              </div>
              
              <div className="space-y-4 max-h-[400px] overflow-y-auto pr-2">
                {teamQuestions.map((q) => (
                  <div key={q.id} className="p-4 rounded-xl bg-muted/30 space-y-3 hover:bg-muted/40 transition-colors cursor-pointer">
                    <div className="flex items-start gap-3">
                      <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center text-primary text-sm font-medium shrink-0">
                        {q.authorInitials}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-1">
                          <span className="font-medium text-sm">{q.author}</span>
                          <span className="text-xs text-muted-foreground flex items-center gap-1">
                            <Clock className="w-3 h-3" />
                            {q.timestamp}
                          </span>
                        </div>
                        <p className="font-medium text-sm">{q.question}</p>
                      </div>
                    </div>
                    <div className="ml-11 text-sm text-muted-foreground">
                      {q.answer}
                    </div>
                    <div className="ml-11 flex flex-wrap gap-2">
                      {q.citations.map((cite, i) => (
                        <span key={i} className="text-citation flex items-center gap-1">
                          <FileText className="w-3 h-3" />
                          {cite}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </GlassCard>
        </div>

        {/* Metrics Summary at Bottom */}
        <GlassCard className="animate-slide-up" hover={false}>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-8 p-4">
            <MetricCircle 
              value={overallMetrics.completeness} 
              label="Review Completeness"
              variant="primary"
            />
            <MetricCircle 
              value={overallMetrics.regulatoryReadiness} 
              label="Regulatory Readiness"
              variant="warning"
            />
            <MetricCircle 
              value={overallMetrics.clinicalViability} 
              label="Clinical Viability"
              variant="success"
            />
            <MetricCircle 
              value={overallMetrics.commercialPotential} 
              label="Commercial Potential"
              variant="success"
            />
          </div>
        </GlassCard>
      </div>
    </AppLayout>
  );
}
