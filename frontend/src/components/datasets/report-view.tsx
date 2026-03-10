"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { datasetsApi } from "@/lib/api";
import { priorityColor, qualityColor } from "@/lib/format";
import { toast } from "sonner";

interface ReportViewProps {
  datasetId: string;
  workspaceId: string;
  analysisResult: Record<string, unknown> | null;
  biDashboard?: Record<string, unknown> | null;
}

interface KeyFigure {
  label: string;
  value: string;
  interpretation: string;
}

interface Insight {
  title: string;
  description: string;
  impact: string;
  type: string;
}

interface Recommendation {
  action: string;
  impact: string;
  priority: string;
  effort?: string;
  kpi_impact?: string;
}

interface NextStep {
  step: string;
  description: string;
}

interface ReportData {
  title: string;
  date?: string;
  executive_summary: string;
  context_scope: string;
  data_quality?: {
    score: number;
    summary: string;
    issues: string[];
    actions_taken: string[];
  };
  descriptive_analysis: {
    overview: string;
    key_figures: KeyFigure[];
    distributions: string;
    temporal_analysis: string;
  } | string;
  deep_analysis: {
    segmentation: string;
    correlations: string;
    patterns: string;
    comparisons: string;
  } | string;
  insights_anomalies: Insight[] | string;
  recommendations: Recommendation[];
  next_steps?: NextStep[];
  limitations: string;
  methodology?: string;
  confidence_level: string;
  confidence_explanation?: string;
}

export default function ReportView({ datasetId, workspaceId, analysisResult, biDashboard }: ReportViewProps) {
  const [report, setReport] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generateReport = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await datasetsApi.fullReport(datasetId, analysisResult, biDashboard);
      setReport(res.data);
      toast.success("Rapport genere avec succes");
      // Save state so report persists
      datasetsApi.saveState(datasetId, analysisResult, biDashboard).catch(() => {});
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Erreur lors de la generation du rapport";
      setError(msg);
      toast.error("Echec de la generation du rapport");
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadPdf = async () => {
    if (!report) return;
    setDownloading(true);
    try {
      const res = await datasetsApi.reportPdf(datasetId, report as unknown as Record<string, unknown>);
      const url = window.URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", "rapport-datavox.pdf");
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
      toast.success("PDF telecharge");
    } catch {
      toast.error("Erreur lors du telechargement du PDF");
    } finally {
      setDownloading(false);
    }
  };

  const effortColor = (effort: string) => {
    switch (effort) {
      case "faible": return "text-green-400";
      case "moyen": return "text-yellow-400";
      case "eleve": return "text-red-400";
      default: return "text-slate-400";
    }
  };

  const impactIcon = (impact: string) => {
    switch (impact) {
      case "fort": return "bg-red-500/20 text-red-400 border-red-500/30";
      case "moyen": return "bg-yellow-500/20 text-yellow-400 border-yellow-500/30";
      case "faible": return "bg-slate-500/20 text-slate-400 border-slate-500/30";
      default: return "bg-slate-500/20 text-slate-400 border-slate-500/30";
    }
  };

  const insightTypeStyle = (type: string) => {
    switch (type) {
      case "insight": return "bg-blue-500/20 text-blue-400 border-blue-500/30";
      case "anomalie": return "bg-red-500/20 text-red-400 border-red-500/30";
      case "opportunite": return "bg-green-500/20 text-green-400 border-green-500/30";
      default: return "bg-slate-500/20 text-slate-400 border-slate-500/30";
    }
  };

  const analysis = analysisResult as { summary?: string; suggested_analyses?: { question: string; type: string; description: string }[] } | null;

  // Pre-report view
  if (!report && !loading) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold text-white">Rapport d&apos;Analyse</h2>
        </div>

        {analysis && (
          <Card className="bg-slate-900 border-slate-800">
            <CardHeader>
              <CardTitle className="text-sm text-purple-400">Resultats de l&apos;analyse IA</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {analysis.summary && (
                <p className="text-slate-300 text-sm">{analysis.summary}</p>
              )}
              {analysis.suggested_analyses && analysis.suggested_analyses.length > 0 && (
                <div>
                  <p className="text-xs text-slate-500 mb-2">Axes identifies:</p>
                  <div className="space-y-1">
                    {analysis.suggested_analyses.map((s, i) => (
                      <div key={i} className="text-xs text-slate-400 flex items-start gap-2">
                        <span className="text-blue-400 mt-0.5">&bull;</span>
                        <span>{s.question} <span className="text-slate-600">({s.type})</span></span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        )}

        {error && (
          <Card className="bg-red-500/10 border-red-500/30">
            <CardContent className="py-3">
              <p className="text-red-400 text-sm">{error}</p>
            </CardContent>
          </Card>
        )}

        <Card className="bg-slate-900 border-slate-800">
          <CardContent className="py-12 text-center">
            <p className="text-slate-400 mb-2">
              Generez un rapport complet et detaille avec:
            </p>
            <div className="flex flex-wrap justify-center gap-2 mb-6 text-xs">
              {["Resume executif", "Qualite des donnees", "Analyse descriptive", "Analyse approfondie",
                "Insights & anomalies", "Recommandations actionnables", "Prochaines etapes", "Limitations"].map((s) => (
                <span key={s} className="px-2 py-1 rounded bg-slate-800 text-slate-400">{s}</span>
              ))}
            </div>
            <Button className="bg-green-600 hover:bg-green-700 px-8" onClick={generateReport}>
              Generer le Rapport Complet
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <div className="text-center space-y-4">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-green-500 mx-auto" />
          <div>
            <p className="text-white font-medium">Generation du rapport en cours...</p>
            <p className="text-slate-400 text-sm mt-1">L&apos;agent redacteur analyse vos donnees en profondeur</p>
            <p className="text-xs text-slate-500 mt-2">Cela peut prendre 20-30 secondes</p>
          </div>
        </div>
      </div>
    );
  }

  if (!report) return null;

  // Parse descriptive_analysis
  const descAnalysis = typeof report.descriptive_analysis === "string"
    ? { overview: report.descriptive_analysis, key_figures: [], distributions: "", temporal_analysis: "" }
    : report.descriptive_analysis || { overview: "", key_figures: [], distributions: "", temporal_analysis: "" };

  // Parse deep_analysis
  const deepAnalysis = typeof report.deep_analysis === "string"
    ? { segmentation: report.deep_analysis, correlations: "", patterns: "", comparisons: "" }
    : report.deep_analysis || { segmentation: "", correlations: "", patterns: "", comparisons: "" };

  // Parse insights
  const insights = Array.isArray(report.insights_anomalies)
    ? report.insights_anomalies
    : typeof report.insights_anomalies === "string"
    ? [{ title: "Insights", description: report.insights_anomalies, impact: "moyen", type: "insight" }]
    : [];

  let sectionNum = 0;
  const nextSection = () => ++sectionNum;

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      {/* Report Header */}
      <div className="border-b border-slate-800 pb-6">
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-3xl font-bold text-white">{report.title || "Rapport d'Analyse"}</h1>
            <div className="flex items-center gap-3 mt-2">
              {report.date && <span className="text-xs text-slate-500">{report.date}</span>}
              <Badge variant="outline" className={`text-xs ${
                report.confidence_level === "haute" ? "text-green-400 border-green-500/30"
                : report.confidence_level === "moyenne" ? "text-yellow-400 border-yellow-500/30"
                : "text-red-400 border-red-500/30"
              }`}>
                Confiance: {report.confidence_level}
              </Badge>
            </div>
            {report.confidence_explanation && (
              <p className="text-xs text-slate-500 mt-1">{report.confidence_explanation}</p>
            )}
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              className="border-green-500/30 text-green-400 hover:bg-green-500/10"
              onClick={handleDownloadPdf}
              disabled={downloading}
            >
              {downloading ? "Telechargement..." : "Telecharger PDF"}
            </Button>
            <Button variant="outline" className="border-slate-700 text-slate-300 hover:bg-slate-800" onClick={generateReport}>
              Regenerer
            </Button>
          </div>
        </div>
      </div>

      {/* Table of Contents */}
      <Card className="bg-slate-900/50 border-slate-800">
        <CardContent className="py-4">
          <p className="text-xs text-slate-500 uppercase tracking-wide mb-2 font-medium">Sommaire</p>
          <div className="grid grid-cols-2 gap-1 text-sm">
            {["Resume Executif", "Contexte & Perimetre", "Qualite des Donnees", "Analyse Descriptive",
              "Analyse Approfondie", "Insights & Anomalies", "Recommandations", "Prochaines Etapes",
              "Limitations", "Methodologie"].map((s, i) => (
              <span key={s} className="text-slate-400 text-xs">
                <span className="text-blue-400/60">{i + 1}.</span> {s}
              </span>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* 1. Executive Summary */}
      <Card className="bg-blue-500/10 border-blue-500/30">
        <CardHeader>
          <CardTitle className="text-blue-400 flex items-center gap-2">
            <span className="text-xs bg-blue-500/20 px-2 py-0.5 rounded">{nextSection()}</span>
            Resume Executif
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-slate-300 text-sm leading-relaxed whitespace-pre-line">{report.executive_summary}</p>
        </CardContent>
      </Card>

      {/* 2. Context & Scope */}
      {report.context_scope && (
        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-sm text-slate-300 flex items-center gap-2">
              <span className="text-xs bg-slate-800 px-2 py-0.5 rounded text-slate-400">{nextSection()}</span>
              Contexte & Perimetre
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{report.context_scope}</p>
          </CardContent>
        </Card>
      )}

      {/* 3. Data Quality */}
      {report.data_quality && (
        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-sm text-slate-300 flex items-center gap-2">
              <span className="text-xs bg-slate-800 px-2 py-0.5 rounded text-slate-400">{nextSection()}</span>
              Qualite des Donnees
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center gap-4">
              <div className={`text-3xl font-bold ${qualityColor(report.data_quality.score)}`}>
                {report.data_quality.score}%
              </div>
              <p className="text-slate-400 text-sm flex-1">{report.data_quality.summary}</p>
            </div>
            {report.data_quality.issues && report.data_quality.issues.length > 0 && (
              <div>
                <p className="text-xs text-red-400/80 font-medium mb-1">Problemes identifies:</p>
                <div className="space-y-1">
                  {report.data_quality.issues.map((issue, i) => (
                    <div key={i} className="text-xs text-slate-400 flex items-start gap-2">
                      <span className="text-red-400 mt-0.5 shrink-0">&#9888;</span>
                      <span>{issue}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            {report.data_quality.actions_taken && report.data_quality.actions_taken.length > 0 && (
              <div>
                <p className="text-xs text-green-400/80 font-medium mb-1">Actions effectuees:</p>
                <div className="space-y-1">
                  {report.data_quality.actions_taken.map((action, i) => (
                    <div key={i} className="text-xs text-slate-400 flex items-start gap-2">
                      <span className="text-green-400 mt-0.5 shrink-0">&#10003;</span>
                      <span>{action}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* 4. Descriptive Analysis */}
      <Card className="bg-slate-900 border-slate-800">
        <CardHeader>
          <CardTitle className="text-sm text-slate-300 flex items-center gap-2">
            <span className="text-xs bg-slate-800 px-2 py-0.5 rounded text-slate-400">{nextSection()}</span>
            Analyse Descriptive
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {descAnalysis.overview && (
            <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{descAnalysis.overview}</p>
          )}

          {/* Key Figures */}
          {descAnalysis.key_figures && descAnalysis.key_figures.length > 0 && (
            <div>
              <p className="text-xs text-blue-400/80 font-medium mb-2">Chiffres cles:</p>
              <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                {descAnalysis.key_figures.map((kf, i) => (
                  <div key={i} className="bg-slate-800/50 rounded-lg p-3 border border-slate-700/50">
                    <p className="text-xs text-slate-500 uppercase tracking-wide">{kf.label}</p>
                    <p className="text-lg font-bold text-white mt-0.5">{kf.value}</p>
                    <p className="text-xs text-slate-400 mt-1">{kf.interpretation}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {descAnalysis.distributions && (
            <div>
              <Separator className="bg-slate-800 my-3" />
              <p className="text-xs text-slate-500 font-medium mb-1">Distributions:</p>
              <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{descAnalysis.distributions}</p>
            </div>
          )}

          {descAnalysis.temporal_analysis && (
            <div>
              <Separator className="bg-slate-800 my-3" />
              <p className="text-xs text-slate-500 font-medium mb-1">Analyse temporelle:</p>
              <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{descAnalysis.temporal_analysis}</p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* 5. Deep Analysis */}
      <Card className="bg-slate-900 border-slate-800">
        <CardHeader>
          <CardTitle className="text-sm text-slate-300 flex items-center gap-2">
            <span className="text-xs bg-slate-800 px-2 py-0.5 rounded text-slate-400">{nextSection()}</span>
            Analyse Approfondie
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {deepAnalysis.segmentation && (
            <div>
              <p className="text-xs text-purple-400/80 font-medium mb-1">Segmentation:</p>
              <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{deepAnalysis.segmentation}</p>
            </div>
          )}
          {deepAnalysis.correlations && (
            <div>
              <Separator className="bg-slate-800 my-3" />
              <p className="text-xs text-cyan-400/80 font-medium mb-1">Correlations:</p>
              <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{deepAnalysis.correlations}</p>
            </div>
          )}
          {deepAnalysis.patterns && (
            <div>
              <Separator className="bg-slate-800 my-3" />
              <p className="text-xs text-blue-400/80 font-medium mb-1">Patterns & Tendances:</p>
              <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{deepAnalysis.patterns}</p>
            </div>
          )}
          {deepAnalysis.comparisons && (
            <div>
              <Separator className="bg-slate-800 my-3" />
              <p className="text-xs text-orange-400/80 font-medium mb-1">Analyses comparatives:</p>
              <p className="text-slate-400 text-sm leading-relaxed whitespace-pre-line">{deepAnalysis.comparisons}</p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* 6. Insights & Anomalies */}
      {insights.length > 0 && (
        <Card className="bg-purple-500/5 border-purple-500/20">
          <CardHeader>
            <CardTitle className="text-purple-400 flex items-center gap-2">
              <span className="text-xs bg-purple-500/20 px-2 py-0.5 rounded">{nextSection()}</span>
              Insights & Anomalies
              <Badge variant="outline" className="text-[10px] text-purple-400 border-purple-500/30 ml-2">
                {insights.length} identifies
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {insights.map((insight, i) => (
              <div key={i} className="p-4 rounded-lg bg-slate-900/80 border border-slate-800">
                <div className="flex items-start justify-between gap-2 mb-2">
                  <p className="text-white text-sm font-medium">{insight.title}</p>
                  <div className="flex gap-1 shrink-0">
                    <Badge variant="outline" className={`text-[10px] ${insightTypeStyle(insight.type)}`}>
                      {insight.type}
                    </Badge>
                    <Badge variant="outline" className={`text-[10px] ${impactIcon(insight.impact)}`}>
                      impact {insight.impact}
                    </Badge>
                  </div>
                </div>
                <p className="text-slate-400 text-sm leading-relaxed">{insight.description}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* 7. Recommendations */}
      {report.recommendations && report.recommendations.length > 0 && (
        <Card className="bg-green-500/5 border-green-500/20">
          <CardHeader>
            <CardTitle className="text-green-400 flex items-center gap-2">
              <span className="text-xs bg-green-500/20 px-2 py-0.5 rounded">{nextSection()}</span>
              Recommandations Actionnables
              <Badge variant="outline" className="text-[10px] text-green-400 border-green-500/30 ml-2">
                {report.recommendations.length} recommandations
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {report.recommendations.map((rec, i) => (
              <div key={i} className="p-4 rounded-lg bg-slate-900/80 border border-slate-800">
                <div className="flex items-start justify-between gap-2 mb-1">
                  <div className="flex items-start gap-2">
                    <span className="text-green-400 font-bold text-sm mt-0.5">{i + 1}.</span>
                    <p className="text-white text-sm font-medium">{rec.action}</p>
                  </div>
                  <div className="flex gap-1 shrink-0">
                    <Badge variant="outline" className={`text-[10px] ${priorityColor(rec.priority)}`}>
                      {rec.priority.replace("_", " ")}
                    </Badge>
                    {rec.effort && (
                      <Badge variant="outline" className={`text-[10px] border-slate-700 ${effortColor(rec.effort)}`}>
                        effort {rec.effort}
                      </Badge>
                    )}
                  </div>
                </div>
                <div className="ml-5">
                  <p className="text-slate-400 text-xs mt-1">{rec.impact}</p>
                  {rec.kpi_impact && (
                    <p className="text-xs text-blue-400/70 mt-1">KPI: {rec.kpi_impact}</p>
                  )}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* 8. Next Steps */}
      {report.next_steps && report.next_steps.length > 0 && (
        <Card className="bg-cyan-500/5 border-cyan-500/20">
          <CardHeader>
            <CardTitle className="text-cyan-400 flex items-center gap-2">
              <span className="text-xs bg-cyan-500/20 px-2 py-0.5 rounded">{nextSection()}</span>
              Prochaines Etapes
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {report.next_steps.map((step, i) => (
              <div key={i} className="flex items-start gap-3">
                <div className="w-6 h-6 rounded-full bg-cyan-500/20 flex items-center justify-center text-cyan-400 text-xs font-bold shrink-0 mt-0.5">
                  {i + 1}
                </div>
                <div>
                  <p className="text-white text-sm font-medium">{step.step}</p>
                  <p className="text-slate-400 text-xs mt-0.5">{step.description}</p>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* 9. Limitations */}
      {report.limitations && (
        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-sm text-slate-500 flex items-center gap-2">
              <span className="text-xs bg-slate-800 px-2 py-0.5 rounded text-slate-500">{nextSection()}</span>
              Limitations & Biais
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-slate-500 text-sm leading-relaxed whitespace-pre-line">{report.limitations}</p>
          </CardContent>
        </Card>
      )}

      {/* 10. Methodology */}
      {report.methodology && (
        <Card className="bg-slate-900 border-slate-800">
          <CardHeader>
            <CardTitle className="text-sm text-slate-500 flex items-center gap-2">
              <span className="text-xs bg-slate-800 px-2 py-0.5 rounded text-slate-500">{nextSection()}</span>
              Methodologie
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-slate-500 text-sm leading-relaxed whitespace-pre-line">{report.methodology}</p>
          </CardContent>
        </Card>
      )}

      {/* Footer */}
      <div className="text-center pt-4 pb-8 border-t border-slate-800">
        <p className="text-xs text-slate-600">Rapport genere par DataVox AI Agent</p>
        <Button
          variant="outline"
          className="border-slate-700 text-slate-400 hover:bg-slate-800 mt-3"
          onClick={generateReport}
        >
          Regenerer le rapport
        </Button>
      </div>
    </div>
  );
}
