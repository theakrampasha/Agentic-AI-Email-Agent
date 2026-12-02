import React, { useEffect, useState } from 'react';
import { Bot, CheckCircle2, Play, Sparkles, Terminal, Trash2, XCircle } from 'lucide-react';
import { agentApi } from '../api/client';

function formatFriendlyError(msg) {
  if (!msg) return '';
  const low = msg.toLowerCase();
  if (low.includes('429') || low.includes('resource_exhausted') || low.includes('quota')) {
    return 'Gemini API quota limit reached (429 RESOURCE_EXHAUSTED). Please wait for quota reset or switch LLM_PROVIDER to "mock" or "ollama" in backend/.env.';
  }
  return msg;
}

const QUICK_PROMPTS = [
  'Fetch all unread emails, analyze them, and draft Professional replies for any high-priority customer or technical support issues.',
  'Find any emails asking about Enterprise pricing or SOC 2 compliance, search the knowledge base, and save a draft reply.',
  'Check for duplicate charge complaints and draft an empathetic, policy-grounded response.',
  'Summarize all promotional or newsletter emails and confirm whether any reply is needed.',
];

const TONES = ['Professional', 'Friendly', 'Formal', 'Concise', 'Detailed'];

export default function AgentConsole() {
  const [prompt, setPrompt] = useState(QUICK_PROMPTS[0]);
  const [tone, setTone] = useState('Professional');
  const [runs, setRuns] = useState([]);
  const [running, setRunning] = useState(false);

  const loadRuns = async () => {
    const data = await agentApi.listRuns(15);
    setRuns(data);
  };

  useEffect(() => {
    loadRuns();
  }, []);

  const handleRun = async (e) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    setRunning(true);
    try {
      await agentApi.run({ prompt: prompt.trim(), tone });
      await loadRuns();
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-slate-900">AI Agent Console</h2>
        <p className="text-sm text-slate-500">
          Instruct the Gemini + LangChain Email Response Agent in natural language and inspect its autonomous tool calls
        </p>
      </div>

      {/* Prompt Form */}
      <form
        onSubmit={handleRun}
        className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-4"
      >
        <div className="flex flex-wrap gap-2">
          {QUICK_PROMPTS.map((qp, idx) => (
            <button
              key={idx}
              type="button"
              onClick={() => setPrompt(qp)}
              className="text-left text-xs px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 text-slate-600 transition"
            >
              {qp.slice(0, 72)}...
            </button>
          ))}
        </div>

        <textarea
          rows={3}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Ask the Email Response Agent to triage, analyze, search policies, or draft replies..."
          className="w-full p-3.5 rounded-xl border border-slate-200 bg-slate-50 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
        />

        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-slate-500">Default Tone:</span>
            <select
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-slate-200 text-xs bg-white"
            >
              {TONES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <button
            type="submit"
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 disabled:opacity-60 text-white text-sm font-medium transition"
          >
            {running ? (
              <>
                <Sparkles className="w-4 h-4 animate-spin" />
                Agent Executing...
              </>
            ) : (
              <>
                <Play className="w-4 h-4" />
                Run Agent
              </>
            )}
          </button>
        </div>
      </form>

      {/* Execution History & Tool Traces */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Terminal className="w-4 h-4 text-indigo-600" />
            Execution & Tool Call Traces
          </h3>
          {runs.some((r) => r.status === 'failed') && (
            <button
              type="button"
              onClick={async () => {
                await agentApi.clearFailedRuns();
                await loadRuns();
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-600"
            >
              <Trash2 className="w-3.5 h-3.5" />
              Clear Failed Runs
            </button>
          )}
        </div>

        {runs.map((run) => (
          <div
            key={run.id}
            className="bg-white rounded-xl border border-slate-200 p-5 shadow-xs space-y-3"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-start gap-2.5">
                <Bot className="w-5 h-5 text-indigo-600 mt-0.5 shrink-0" />
                <div>
                  <p className="text-sm font-semibold text-slate-900">
                    {run.user_request}
                  </p>
                  <p className="text-xs text-slate-400">
                    Run #{run.id} • {run.iterations_used} LLM turns •{' '}
                    {new Date(run.created_at).toLocaleString()}
                  </p>
                </div>
              </div>
              <span
                className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium ${
                  run.status === 'completed'
                    ? 'bg-emerald-100 text-emerald-700'
                    : 'bg-rose-100 text-rose-700'
                }`}
              >
                {run.status === 'completed' ? (
                  <CheckCircle2 className="w-3.5 h-3.5" />
                ) : (
                  <XCircle className="w-3.5 h-3.5" />
                )}
                {run.status}
              </span>
            </div>

            {/* Tool Calls */}
            {run.tool_calls?.length > 0 && (
              <div className="space-y-2 pl-7">
                {run.tool_calls.map((tc, i) => (
                  <div
                    key={i}
                    className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between font-mono">
                      <span className="font-semibold text-indigo-700">
                        {i + 1}. {tc.tool_name}({JSON.stringify(tc.args)})
                      </span>
                      <span className="text-slate-400">{tc.duration_ms} ms</span>
                    </div>
                    <p className="text-slate-600 font-mono break-all">
                      {tc.result_summary}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {/* Final Response or Error */}
            {run.final_response && (
              <div className="ml-7 p-3.5 rounded-lg bg-indigo-50/70 border border-indigo-100 text-sm text-slate-800 whitespace-pre-wrap">
                {run.final_response}
              </div>
            )}
            {run.error_message && (
              <div
                className={`ml-7 p-3.5 rounded-lg border text-sm ${
                  run.error_message.toLowerCase().includes('quota') ||
                  run.error_message.includes('429')
                    ? 'bg-amber-50 border-amber-200 text-amber-900'
                    : 'bg-rose-50 border-rose-200 text-rose-700'
                }`}
              >
                {run.error_message.toLowerCase().includes('quota') ||
                run.error_message.includes('429') ? (
                  <div className="space-y-1">
                    <p className="font-semibold">AI Quota Limit Reached</p>
                    <p>{formatFriendlyError(run.error_message)}</p>
                  </div>
                ) : (
                  formatFriendlyError(run.error_message)
                )}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
