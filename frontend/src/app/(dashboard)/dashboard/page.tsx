"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { workspacesApi } from "@/lib/api";
import { toast } from "sonner";

interface Workspace {
  id: string;
  name: string;
  description: string | null;
  plan: string;
  created_at: string;
}

export default function DashboardPage() {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadWorkspaces();
  }, []);

  const loadWorkspaces = async () => {
    try {
      const res = await workspacesApi.list();
      setWorkspaces(res.data);
    } catch (err: unknown) {
      const status = (err as { response?: { status?: number } })?.response?.status;
      if (status && status !== 401) {
        toast.error("Erreur lors du chargement des workspaces");
      }
    } finally {
      setLoading(false);
    }
  };

  const createWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await workspacesApi.create(newName, newDesc || undefined);
      setNewName("");
      setNewDesc("");
      setShowCreate(false);
      toast.success("Workspace cree avec succes");
      loadWorkspaces();
    } catch {
      toast.error("Erreur lors de la creation du workspace");
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold">Workspaces</h1>
          <p className="text-slate-400 mt-1">Gerez vos projets d&apos;analyse</p>
        </div>
        <Button onClick={() => setShowCreate(!showCreate)} className="bg-blue-600 hover:bg-blue-700">
          + Nouveau Workspace
        </Button>
      </div>

      {showCreate && (
        <Card className="mb-6 bg-slate-900 border-slate-800">
          <CardContent className="pt-6">
            <form onSubmit={createWorkspace} className="flex gap-4">
              <Input
                placeholder="Nom du workspace"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                className="bg-slate-800 border-slate-700 text-white"
                required
              />
              <Input
                placeholder="Description (optionnel)"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
                className="bg-slate-800 border-slate-700 text-white"
              />
              <Button type="submit" className="bg-blue-600 hover:bg-blue-700 whitespace-nowrap">
                Creer
              </Button>
            </form>
          </CardContent>
        </Card>
      )}

      {loading ? (
        <div className="text-slate-400">Chargement...</div>
      ) : workspaces.length === 0 ? (
        <Card className="bg-slate-900 border-slate-800">
          <CardContent className="py-16 text-center">
            <p className="text-slate-400 text-lg mb-4">Aucun workspace pour l&apos;instant</p>
            <Button onClick={() => setShowCreate(true)} className="bg-blue-600 hover:bg-blue-700">
              Creer votre premier workspace
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {workspaces.map((w) => (
            <Card key={w.id} className="bg-slate-900 border-slate-800 hover:border-blue-500/30 transition h-full">
              <Link href={`/workspace/${w.id}`}>
                <CardHeader>
                  <CardTitle className="text-white">{w.name}</CardTitle>
                </CardHeader>
                <CardContent>
                  {w.description && (
                    <p className="text-sm text-slate-400 mb-3">{w.description}</p>
                  )}
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span className="px-2 py-1 rounded bg-blue-500/10 text-blue-400">{w.plan}</span>
                    <span>{new Date(w.created_at).toLocaleDateString("fr-FR")}</span>
                  </div>
                </CardContent>
              </Link>
              <CardContent className="pt-0">
                <Button
                  size="sm"
                  variant="outline"
                  className="w-full border-red-500/30 text-red-400 hover:bg-red-500/10 hover:text-red-300"
                  onClick={async (e) => {
                    e.preventDefault();
                    if (confirm(`Supprimer le workspace "${w.name}" ?`)) {
                      await workspacesApi.delete(w.id);
                      loadWorkspaces();
                    }
                  }}
                >
                  Supprimer
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
