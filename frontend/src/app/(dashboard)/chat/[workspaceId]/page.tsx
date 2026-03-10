"use client";

import { useEffect, useState, useRef } from "react";
import { useParams, useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { chatApi, datasetsApi } from "@/lib/api";
import ChatMessage from "@/components/chat/chat-message";

interface Message {
  role: "user" | "assistant";
  content: string;
  sql_query?: string;
  python_code?: string;
  visualizations?: unknown[];
  suggestions?: string[];
}

interface Dataset {
  id: string;
  name: string;
  row_count: number;
  column_count: number;
}

export default function ChatPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const workspaceId = params.workspaceId as string;
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasets, setSelectedDatasets] = useState<string[]>([]);
  const [autoSent, setAutoSent] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const dsParam = searchParams.get("datasets");
    datasetsApi.list(workspaceId).then((res) => {
      setDatasets(res.data);
      if (dsParam) {
        setSelectedDatasets([dsParam]);
      } else if (res.data.length > 0) {
        setSelectedDatasets([res.data[0].id]);
      }
    });
  }, [workspaceId, searchParams]);

  // Auto-send question from URL param
  useEffect(() => {
    const q = searchParams.get("q");
    if (q && !autoSent && selectedDatasets.length > 0) {
      setAutoSent(true);
      setInput("");
      setMessages((prev) => [...prev, { role: "user", content: q }]);
      setLoading(true);
      chatApi.send(workspaceId, q, undefined, selectedDatasets).then((res) => {
        setSessionId(res.data.session_id);
        setMessages((prev) => [
          ...prev,
          {
            role: "assistant",
            content: res.data.message.content,
            sql_query: res.data.message.sql_query,
            python_code: res.data.message.python_code,
            visualizations: res.data.message.visualizations,
            suggestions: res.data.message.suggestions,
          },
        ]);
      }).catch(() => {
        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: "Erreur lors du traitement de votre demande." },
        ]);
      }).finally(() => setLoading(false));
    }
  }, [searchParams, autoSent, selectedDatasets, workspaceId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: userMsg }]);
    setLoading(true);

    try {
      const res = await chatApi.send(workspaceId, userMsg, sessionId || undefined, selectedDatasets);
      setSessionId(res.data.session_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.data.message.content,
          sql_query: res.data.message.sql_query,
          python_code: res.data.message.python_code,
          visualizations: res.data.message.visualizations,
          suggestions: res.data.message.suggestions,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Erreur lors du traitement de votre demande." },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleSuggestionClick = (suggestion: string) => {
    setInput(suggestion);
  };

  const toggleDataset = (id: string) => {
    setSelectedDatasets((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    );
  };

  return (
    <div className="flex flex-col h-[calc(100vh-4rem)]">
      {/* Dataset selector */}
      <div className="flex items-center gap-2 mb-4 flex-wrap">
        <span className="text-sm text-slate-400">Datasets actifs:</span>
        {datasets.map((ds) => (
          <Badge
            key={ds.id}
            variant={selectedDatasets.includes(ds.id) ? "default" : "outline"}
            className={`cursor-pointer ${
              selectedDatasets.includes(ds.id)
                ? "bg-blue-600 hover:bg-blue-700"
                : "hover:bg-slate-800"
            }`}
            onClick={() => toggleDataset(ds.id)}
          >
            {ds.name} ({ds.row_count} lignes)
          </Badge>
        ))}
        {datasets.length === 0 && (
          <span className="text-sm text-slate-500">Aucun dataset. Uploadez un fichier d&apos;abord.</span>
        )}
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-4 pb-4">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <h2 className="text-2xl font-bold text-white mb-2">Chat Analytique DataVox</h2>
            <p className="text-slate-400 mb-8 max-w-lg">
              Posez vos questions en francais. L&apos;IA analyse vos donnees, genere des graphiques et des recommandations.
            </p>
            <div className="grid grid-cols-2 gap-3 max-w-lg">
              {[
                "Quel est mon chiffre d'affaires total ?",
                "Compare mes performances par region",
                "Segmente mes clients par comportement",
                "Predis mes ventes pour les 6 prochains mois",
              ].map((q) => (
                <Card
                  key={q}
                  className="bg-slate-900 border-slate-800 hover:border-blue-500/30 cursor-pointer transition"
                  onClick={() => setInput(q)}
                >
                  <CardContent className="p-3 text-sm text-slate-300">{q}</CardContent>
                </Card>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <ChatMessage key={i} message={msg} onSuggestionClick={handleSuggestionClick} />
        ))}

        {loading && (
          <div className="flex items-center gap-2 text-blue-400 text-sm px-4">
            <div className="w-2 h-2 rounded-full bg-blue-400 animate-pulse" />
            Les agents analysent vos donnees...
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <form onSubmit={sendMessage} className="flex gap-3 pt-4 border-t border-slate-800">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Posez votre question..."
          className="flex-1 bg-slate-900 border border-slate-700 rounded-lg px-4 py-3 text-white placeholder:text-slate-500 focus:outline-none focus:border-blue-500"
          disabled={loading}
        />
        <Button type="submit" className="bg-blue-600 hover:bg-blue-700 px-6" disabled={loading || !input.trim()}>
          Envoyer
        </Button>
      </form>
    </div>
  );
}
