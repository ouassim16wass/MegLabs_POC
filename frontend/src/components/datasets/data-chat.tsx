"use client";

import { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { chatApi } from "@/lib/api";
import ChartRenderer from "@/components/charts/chart-renderer";

interface DataChatProps {
  workspaceId: string;
  datasetId: string;
}

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  visualizations?: { type: string; title: string; data: Record<string, unknown> }[];
  pending_action?: {
    description: string;
    code: string;
    action_type: string;
  } | null;
  sql_query?: string;
  python_code?: string;
}

export default function DataChat({ workspaceId, datasetId }: DataChatProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Load most recent session on mount
  useEffect(() => {
    const loadHistory = async () => {
      try {
        const sessionsRes = await chatApi.listSessions(workspaceId);
        const sessions = sessionsRes.data;
        if (sessions && sessions.length > 0) {
          const latestSession = sessions[0];
          setSessionId(latestSession.id);
          const msgsRes = await chatApi.getMessages(latestSession.id);
          const history: ChatMessage[] = (msgsRes.data || []).map((m: { role: string; content: string; sql_query?: string; python_code?: string; visualizations?: ChatMessage["visualizations"] }) => ({
            role: m.role as "user" | "assistant",
            content: m.content,
            sql_query: m.sql_query || undefined,
            python_code: m.python_code || undefined,
            visualizations: m.visualizations || undefined,
          }));
          if (history.length > 0) setMessages(history);
        }
      } catch {
        // No history available
      }
    };
    loadHistory();
  }, [workspaceId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const clearConversation = () => {
    setMessages([]);
    setSessionId(null);
  };

  const sendMessage = async (text?: string) => {
    const msg = text || input.trim();
    if (!msg || loading) return;
    setInput("");

    const userMsg: ChatMessage = { role: "user", content: msg };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const res = await chatApi.send(workspaceId, msg, sessionId || undefined, [datasetId]);
      if (!sessionId) setSessionId(res.data.session_id);

      const assistantMsg: ChatMessage = {
        role: "assistant",
        content: res.data.message.content,
        visualizations: res.data.message.visualizations || undefined,
        sql_query: res.data.message.sql_query || undefined,
        python_code: res.data.message.python_code || undefined,
        pending_action: res.data.message.pending_action || null,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Erreur de connexion. Verifiez que le backend est en marche." },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const confirmAction = async (msgIndex: number) => {
    const msg = messages[msgIndex];
    if (!msg.pending_action || loading) return;

    // Clear the pending_action from the message
    setMessages((prev) =>
      prev.map((m, i) => (i === msgIndex ? { ...m, pending_action: null } : m))
    );

    setLoading(true);
    try {
      const res = await chatApi.send(
        workspaceId,
        `Executer: ${msg.pending_action.description}`,
        sessionId || undefined,
        [datasetId],
        true
      );
      if (!sessionId) setSessionId(res.data.session_id);

      const assistantMsg: ChatMessage = {
        role: "assistant",
        content: res.data.message.content,
        visualizations: res.data.message.visualizations || undefined,
        sql_query: res.data.message.sql_query || undefined,
        python_code: res.data.message.python_code || undefined,
        pending_action: res.data.message.pending_action || null,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Erreur lors de l'execution du calcul." },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const rejectAction = (msgIndex: number) => {
    setMessages((prev) =>
      prev.map((m, i) =>
        i === msgIndex ? { ...m, pending_action: null, content: m.content + "\n\n_Action annulee._" } : m
      )
    );
  };

  const quickActions = [
    "Quel est le chiffre d'affaires total ?",
    "Montre-moi la repartition par categorie",
    "Calcule la moyenne par mois",
    "Quels sont les top 5 produits ?",
  ];

  return (
    <div className="flex flex-col h-[600px] bg-slate-900 rounded-xl border border-slate-800">
      {/* Header */}
      <div className="px-4 py-3 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
          <h3 className="text-white text-sm font-medium">Assistant Data IA</h3>
          <Badge variant="outline" className="text-[10px] text-slate-400 border-slate-600">
            Analyse interactive
          </Badge>
          {messages.length > 0 && (
            <button
              onClick={clearConversation}
              className="ml-auto text-[10px] text-slate-500 hover:text-slate-300 transition"
            >
              Effacer
            </button>
          )}
        </div>
        <p className="text-xs text-slate-500 mt-0.5">
          Posez vos questions, demandez des calculs personnalises, l&apos;IA vous propose et vous validez
        </p>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
        {messages.length === 0 && (
          <div className="text-center py-8">
            <p className="text-slate-400 text-sm mb-4">
              Demandez-moi de calculer, analyser ou expliquer vos donnees.
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              {quickActions.map((action, i) => (
                <button
                  key={i}
                  onClick={() => sendMessage(action)}
                  className="px-3 py-1.5 rounded-full bg-slate-800 text-slate-400 text-xs hover:bg-slate-700 hover:text-slate-300 transition"
                >
                  {action}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[85%] rounded-lg px-3 py-2 ${
              msg.role === "user"
                ? "bg-blue-600 text-white"
                : "bg-slate-800 text-slate-300"
            }`}>
              <p className="text-sm whitespace-pre-wrap">{msg.content}</p>

              {/* SQL Query — collapsed by default */}
              {msg.sql_query && (
                <details className="mt-2 bg-slate-900/50 rounded">
                  <summary className="text-[10px] text-slate-500 cursor-pointer px-2 py-1 hover:text-slate-400">
                    Voir la requete SQL
                  </summary>
                  <div className="px-2 pb-2">
                    <code className="text-xs text-cyan-400 font-mono">{msg.sql_query}</code>
                  </div>
                </details>
              )}

              {/* Python Code — collapsed by default */}
              {msg.python_code && (
                <details className="mt-2 bg-slate-900/50 rounded">
                  <summary className="text-[10px] text-slate-500 cursor-pointer px-2 py-1 hover:text-slate-400">
                    Voir le code Python
                  </summary>
                  <div className="px-2 pb-2">
                    <code className="text-xs text-green-400 font-mono whitespace-pre">{msg.python_code}</code>
                  </div>
                </details>
              )}

              {/* Visualizations */}
              {msg.visualizations && msg.visualizations.length > 0 && (
                <div className="mt-2 space-y-2">
                  {msg.visualizations.map((viz, vi) => (
                    <Card key={vi} className="bg-slate-900/50 border-slate-700">
                      <CardContent className="py-2">
                        <ChartRenderer chart={{ type: viz.type, title: viz.title, data: viz.data }} />
                      </CardContent>
                    </Card>
                  ))}
                </div>
              )}

              {/* Pending Action — validation buttons */}
              {msg.pending_action && (
                <div className="mt-3 flex gap-2">
                  <Button
                    size="sm"
                    className="bg-green-600 hover:bg-green-700 text-white text-xs px-3"
                    onClick={() => confirmAction(i)}
                    disabled={loading}
                  >
                    Valider et executer
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="border-red-500/40 text-red-400 hover:bg-red-500/10 text-xs px-3"
                    onClick={() => rejectAction(i)}
                  >
                    Annuler
                  </Button>
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="bg-slate-800 rounded-lg px-3 py-2">
              <div className="flex gap-1">
                <span className="w-2 h-2 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                <span className="w-2 h-2 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
                <span className="w-2 h-2 bg-slate-500 rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <div className="px-4 py-3 border-t border-slate-800">
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ex: Calcule le panier moyen par region en euros..."
            className="flex-1 bg-slate-800 text-white text-sm rounded-lg px-3 py-2 border border-slate-700 focus:border-blue-500 focus:outline-none placeholder:text-slate-500"
            disabled={loading}
          />
          <Button
            size="sm"
            className="bg-blue-600 hover:bg-blue-700 px-4"
            onClick={() => sendMessage()}
            disabled={loading || !input.trim()}
          >
            Envoyer
          </Button>
        </div>
      </div>
    </div>
  );
}
