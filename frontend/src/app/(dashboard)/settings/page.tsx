"use client";

import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";

export default function SettingsPage() {
  const [user, setUser] = useState<{ full_name: string; email: string } | null>(null);
  const [fullName, setFullName] = useState("");

  useEffect(() => {
    const userData = localStorage.getItem("user");
    if (userData) {
      const parsed = JSON.parse(userData);
      setUser(parsed);
      setFullName(parsed.full_name || "");
    }
  }, []);

  const handleSave = () => {
    if (!user) return;
    const updated = { ...user, full_name: fullName };
    localStorage.setItem("user", JSON.stringify(updated));
    setUser(updated);
    toast.success("Profil mis a jour");
  };

  if (!user) {
    return (
      <div className="flex items-center justify-center py-20">
        <p className="text-slate-400">Chargement...</p>
      </div>
    );
  }

  return (
    <div className="max-w-2xl">
      <h1 className="text-3xl font-bold mb-6">Parametres</h1>

      {/* Profile */}
      <Card className="bg-slate-900 border-slate-800 mb-6">
        <CardHeader>
          <CardTitle className="text-white text-lg">Profil</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label className="text-slate-400">Email</Label>
            <Input
              value={user.email}
              disabled
              className="bg-slate-800 border-slate-700 text-slate-500"
            />
            <p className="text-xs text-slate-600">L&apos;email ne peut pas etre modifie</p>
          </div>

          <div className="space-y-2">
            <Label className="text-slate-400">Nom complet</Label>
            <Input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="bg-slate-800 border-slate-700 text-white"
              placeholder="Votre nom"
            />
          </div>

          <Button
            className="bg-blue-600 hover:bg-blue-700"
            onClick={handleSave}
            disabled={fullName === user.full_name}
          >
            Enregistrer
          </Button>
        </CardContent>
      </Card>

      {/* Preferences */}
      <Card className="bg-slate-900 border-slate-800 mb-6">
        <CardHeader>
          <CardTitle className="text-white text-lg">Preferences</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-white text-sm">Theme sombre</p>
              <p className="text-slate-500 text-xs">L&apos;application est en mode sombre par defaut</p>
            </div>
            <div className="px-3 py-1 rounded bg-slate-800 text-slate-400 text-xs">Actif</div>
          </div>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-white text-sm">Langue</p>
              <p className="text-slate-500 text-xs">Langue de l&apos;interface</p>
            </div>
            <div className="px-3 py-1 rounded bg-slate-800 text-slate-400 text-xs">Francais</div>
          </div>
        </CardContent>
      </Card>

      {/* Plan */}
      <Card className="bg-slate-900 border-slate-800">
        <CardHeader>
          <CardTitle className="text-white text-lg">Abonnement</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-white text-sm font-medium">Plan Starter</p>
              <p className="text-slate-500 text-xs">Gratuit — fonctionnalites de base</p>
            </div>
            <Button variant="outline" className="border-blue-500/30 text-blue-400 hover:bg-blue-500/10" disabled>
              Upgrade (bientot)
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
