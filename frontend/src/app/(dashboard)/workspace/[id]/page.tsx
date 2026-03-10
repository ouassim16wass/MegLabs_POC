"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { workspacesApi, datasetsApi } from "@/lib/api";
import { qualityColor } from "@/lib/format";
import { toast } from "sonner";
import FileUpload from "@/components/datasets/file-upload";
import DataExplorer from "@/components/datasets/data-explorer";
import DashboardView from "@/components/datasets/dashboard-view";
import ReportView from "@/components/datasets/report-view";
import MLView from "@/components/datasets/ml-view";
import DataChat from "@/components/datasets/data-chat";

interface Dataset {
  id: string;
  name: string;
  original_filename: string;
  file_type: string;
  row_count: number;
  column_count: number;
  quality_score: { overall: number } | null;
  status: string;
  created_at: string;
}

export default function WorkspacePage() {
  const params = useParams();
  const workspaceId = params.id as string;
  const [workspace, setWorkspace] = useState<{ name: string; description: string } | null>(null);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [activeDatasetId, setActiveDatasetId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState("donnees");
  const [analysisResult, setAnalysisResult] = useState<Record<string, unknown> | null>(null);
  const [biDashboardData, setBiDashboardData] = useState<Record<string, unknown> | null>(null);
  const [chatOpen, setChatOpen] = useState(false);
  const [mergeMode, setMergeMode] = useState(false);
  const [selectedForMerge, setSelectedForMerge] = useState<Set<string>>(new Set());
  const [merging, setMerging] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [wsRes, dsRes] = await Promise.all([
        workspacesApi.get(workspaceId),
        datasetsApi.list(workspaceId),
      ]);
      setWorkspace(wsRes.data);
      setDatasets(dsRes.data);
    } catch (err: unknown) {
      const status = (err as { response?: { status?: number } })?.response?.status;
      if (status === 404) {
        toast.error("Workspace introuvable");
      } else if (status && status !== 401) {
        toast.error("Erreur lors du chargement des donnees");
      }
    }
  }, [workspaceId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleUploadComplete = async () => {
    await loadData();
  };

  const handleDatasetSelect = async (dsId: string) => {
    setActiveDatasetId(dsId);
    setActiveTab("exploration");

    // Try to restore persisted state
    try {
      const res = await datasetsApi.get(dsId);
      const ds = res.data;
      if (ds.ai_analysis) {
        setAnalysisResult(ds.ai_analysis);
      } else {
        setAnalysisResult(null);
      }
      if (ds.bi_dashboard_data) {
        setBiDashboardData(ds.bi_dashboard_data);
      } else {
        setBiDashboardData(null);
      }
    } catch {
      setAnalysisResult(null);
      setBiDashboardData(null);
    }
  };

  const handleAnalysisDone = (result: Record<string, unknown>) => {
    setAnalysisResult(result);
    // Persist analysis state
    if (activeDatasetId) {
      datasetsApi.saveState(activeDatasetId, result, biDashboardData).catch(() => {});
    }
  };

  const handleBiDashboardReady = (data: Record<string, unknown>) => {
    setBiDashboardData(data);
    // Persist dashboard state
    if (activeDatasetId) {
      datasetsApi.saveState(activeDatasetId, analysisResult, data).catch(() => {});
    }
  };

  const handleGoToDashboard = () => {
    setActiveTab("dashboard");
  };

  const handleGoToReport = () => {
    setActiveTab("rapport");
  };

  const toggleMergeSelect = (dsId: string) => {
    setSelectedForMerge((prev) => {
      const next = new Set(prev);
      if (next.has(dsId)) next.delete(dsId);
      else next.add(dsId);
      return next;
    });
  };

  const handleMerge = async () => {
    if (selectedForMerge.size < 2) return;
    setMerging(true);
    try {
      const res = await datasetsApi.merge(Array.from(selectedForMerge), workspaceId);
      const strategy = res.data.strategy;
      toast.success(`Fusion reussie (${strategy?.strategy || "concat"}) - ${res.data.row_count} lignes`);
      setMergeMode(false);
      setSelectedForMerge(new Set());
      await loadData();
    } catch {
      toast.error("Erreur lors de la fusion des datasets");
    } finally {
      setMerging(false);
    }
  };

  const steps = [
    { key: "donnees", label: "1. Donnees", enabled: true },
    { key: "exploration", label: "2. Exploration & Nettoyage", enabled: !!activeDatasetId },
    { key: "dashboard", label: "3. Dashboard BI", enabled: !!activeDatasetId },
    { key: "ml", label: "4. IA & Predictions", enabled: !!activeDatasetId },
    { key: "rapport", label: "5. Rapport", enabled: !!activeDatasetId },
  ];

  const activeDataset = datasets.find((d) => d.id === activeDatasetId);

  return (
    <div>
      {/* Breadcrumbs */}
      <nav className="flex items-center gap-1.5 text-sm text-slate-500 mb-4">
        <a href="/dashboard" className="hover:text-slate-300 transition">Workspaces</a>
        <span>/</span>
        <span className="text-slate-300">{workspace?.name || "..."}</span>
        {activeDataset && (
          <>
            <span>/</span>
            <span className="text-blue-400">{activeDataset.name}</span>
          </>
        )}
      </nav>

      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-3xl font-bold">{workspace?.name || "..."}</h1>
          {workspace?.description && (
            <p className="text-slate-400 mt-1">{workspace.description}</p>
          )}
        </div>
      </div>

      {/* Progress steps */}
      <div className="flex items-center gap-1 mb-6">
        {steps.map((step, i) => (
          <div key={step.key} className="flex items-center">
            <button
              onClick={() => step.enabled && setActiveTab(step.key)}
              disabled={!step.enabled}
              className={`px-3 py-1.5 rounded-full text-xs font-medium transition ${
                activeTab === step.key
                  ? "bg-blue-600 text-white"
                  : step.enabled
                  ? "bg-slate-800 text-slate-300 hover:bg-slate-700 cursor-pointer"
                  : "bg-slate-900 text-slate-600 cursor-not-allowed"
              }`}
            >
              {step.label}
            </button>
            {i < steps.length - 1 && (
              <div className={`w-8 h-0.5 mx-1 ${step.enabled ? "bg-blue-600/50" : "bg-slate-800"}`} />
            )}
          </div>
        ))}
      </div>

      <Tabs value={activeTab} onValueChange={setActiveTab} className="space-y-6">
        <TabsList className="hidden">
          <TabsTrigger value="donnees">Donnees</TabsTrigger>
          <TabsTrigger value="exploration">Exploration</TabsTrigger>
          <TabsTrigger value="dashboard">Dashboard</TabsTrigger>
          <TabsTrigger value="ml">ML</TabsTrigger>
          <TabsTrigger value="rapport">Rapport</TabsTrigger>
        </TabsList>

        {/* STEP 1: Upload + dataset list */}
        <TabsContent value="donnees" className="space-y-6">
          <FileUpload workspaceId={workspaceId} onUploadComplete={handleUploadComplete} />

          {datasets.length > 0 && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-semibold text-slate-300">Vos datasets</h3>
                <div className="flex gap-2">
                  {mergeMode ? (
                    <>
                      <Button
                        size="sm"
                        className="bg-purple-600 hover:bg-purple-700 disabled:opacity-50"
                        disabled={selectedForMerge.size < 2 || merging}
                        onClick={handleMerge}
                      >
                        {merging ? "Fusion en cours..." : `Fusionner (${selectedForMerge.size})`}
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        className="border-slate-700 text-slate-400 hover:bg-slate-800"
                        onClick={() => { setMergeMode(false); setSelectedForMerge(new Set()); }}
                      >
                        Annuler
                      </Button>
                    </>
                  ) : (
                    datasets.length >= 2 && (
                      <Button
                        size="sm"
                        variant="outline"
                        className="border-purple-500/30 text-purple-400 hover:bg-purple-500/10"
                        onClick={() => setMergeMode(true)}
                      >
                        Fusionner des datasets
                      </Button>
                    )
                  )}
                </div>
              </div>
              {mergeMode && (
                <p className="text-sm text-purple-300 bg-purple-500/10 border border-purple-500/20 rounded-lg px-3 py-2">
                  Selectionnez au moins 2 datasets a fusionner. L&apos;IA detectera automatiquement les colonnes communes pour la jointure.
                </p>
              )}
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {datasets.map((ds) => (
                  <Card
                    key={ds.id}
                    className={`bg-slate-900 border-slate-800 cursor-pointer transition hover:border-blue-500/50 ${
                      activeDatasetId === ds.id ? "border-blue-500 ring-1 ring-blue-500/30" : ""
                    } ${mergeMode && selectedForMerge.has(ds.id) ? "border-purple-500 ring-1 ring-purple-500/30" : ""}`}
                    onClick={() => mergeMode ? toggleMergeSelect(ds.id) : handleDatasetSelect(ds.id)}
                  >
                    <CardHeader className="pb-2">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2 min-w-0">
                          {mergeMode && (
                            <div className={`w-5 h-5 rounded border-2 flex items-center justify-center shrink-0 transition ${
                              selectedForMerge.has(ds.id) ? "bg-purple-600 border-purple-600" : "border-slate-600"
                            }`}>
                              {selectedForMerge.has(ds.id) && (
                                <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                                </svg>
                              )}
                            </div>
                          )}
                          <CardTitle className="text-white text-base truncate">{ds.name}</CardTitle>
                        </div>
                        <Badge variant="outline" className="text-xs shrink-0 ml-2">
                          {ds.file_type.toUpperCase()}
                        </Badge>
                      </div>
                    </CardHeader>
                    <CardContent>
                      <div className="flex items-center gap-4 text-sm text-slate-400">
                        <span>{ds.row_count?.toLocaleString()} lignes</span>
                        <span>{ds.column_count} col.</span>
                        {ds.quality_score && (
                          <span className={qualityColor(ds.quality_score.overall)}>
                            {ds.quality_score.overall}%
                          </span>
                        )}
                      </div>
                      <div className="flex gap-2 mt-3">
                        <Button
                          size="sm"
                          className="flex-1 bg-slate-800 hover:bg-slate-700 text-slate-300"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDatasetSelect(ds.id);
                          }}
                        >
                          Explorer
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="border-slate-700 text-slate-400 hover:bg-slate-800"
                          onClick={async (e) => {
                            e.stopPropagation();
                            try {
                              const res = await datasetsApi.exportCsv(ds.id);
                              const url = window.URL.createObjectURL(new Blob([res.data]));
                              const link = document.createElement("a");
                              link.href = url;
                              link.setAttribute("download", `${ds.name}.csv`);
                              document.body.appendChild(link);
                              link.click();
                              link.remove();
                              window.URL.revokeObjectURL(url);
                              toast.success("CSV exporte");
                            } catch {
                              toast.error("Erreur lors de l'export CSV");
                            }
                          }}
                        >
                          CSV
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="border-red-500/30 text-red-400 hover:bg-red-500/10"
                          onClick={async (e) => {
                            e.stopPropagation();
                            if (confirm(`Supprimer "${ds.name}" ?`)) {
                              await datasetsApi.delete(ds.id);
                              if (activeDatasetId === ds.id) setActiveDatasetId(null);
                              toast.success(`"${ds.name}" supprime`);
                              await loadData();
                            }
                          }}
                        >
                          Supprimer
                        </Button>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>
          )}
        </TabsContent>

        {/* STEP 2: Exploration + Cleaning + AI Analysis */}
        <TabsContent value="exploration">
          {activeDatasetId && (
            <DataExplorer
              datasetId={activeDatasetId}
              workspaceId={workspaceId}
              onAnalysisDone={handleAnalysisDone}
              onGoToDashboard={handleGoToDashboard}
            />
          )}
        </TabsContent>

        {/* STEP 3: Dashboard BI */}
        <TabsContent value="dashboard">
          {activeDatasetId && (
            <DashboardView
              datasetId={activeDatasetId}
              workspaceId={workspaceId}
              analysisResult={analysisResult}
              onGoToReport={handleGoToReport}
              onBiDashboardReady={handleBiDashboardReady}
            />
          )}
        </TabsContent>

        {/* STEP 4: Data Science / ML */}
        <TabsContent value="ml">
          {activeDatasetId && (
            <MLView
              datasetId={activeDatasetId}
              workspaceId={workspaceId}
              analysisResult={analysisResult}
            />
          )}
        </TabsContent>

        {/* STEP 5: Report */}
        <TabsContent value="rapport">
          {activeDatasetId && (
            <ReportView
              datasetId={activeDatasetId}
              workspaceId={workspaceId}
              analysisResult={analysisResult}
              biDashboard={biDashboardData}
            />
          )}
        </TabsContent>
      </Tabs>

      {/* Floating chat toggle */}
      {activeDatasetId && (
        <>
          <button
            onClick={() => setChatOpen((v) => !v)}
            className={`fixed bottom-6 right-6 z-50 w-14 h-14 rounded-full shadow-lg flex items-center justify-center text-2xl transition ${
              chatOpen
                ? "bg-red-600 hover:bg-red-700 text-white"
                : "bg-blue-600 hover:bg-blue-700 text-white"
            }`}
          >
            {chatOpen ? "✕" : "💬"}
          </button>

          {chatOpen && (
            <div className="fixed bottom-24 right-6 z-50 w-[420px] shadow-2xl rounded-xl overflow-hidden">
              <DataChat workspaceId={workspaceId} datasetId={activeDatasetId} />
            </div>
          )}
        </>
      )}
    </div>
  );
}
