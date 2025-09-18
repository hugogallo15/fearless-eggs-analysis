import { FormEvent, useCallback, useMemo, useState } from "react";
import { useUploads } from "./hooks/useUploads";
import { AnalysisResponsePayload, ChatMessage, ChatResponsePayload, InsightSummary, MetricSummary } from "./types";

const numberFormatter = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 2,
});

const formatNumber = (value: number) => numberFormatter.format(value);

const App = () => {
  const {
    files,
    serverFiles,
    isUploading,
    onDrop,
    upload,
    removeLocal,
    clearServerFiles,
    resetLocal,
  } = useUploads();

  const [dragActive, setDragActive] = useState(false);
  const [analysis, setAnalysis] = useState<AnalysisResponsePayload | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [title, setTitle] = useState("Investor Update");
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatError, setChatError] = useState<string | null>(null);
  const [isChatting, setIsChatting] = useState(false);

  const handleFileInput = useCallback<React.ChangeEventHandler<HTMLInputElement>>(
    (event) => {
      if (!event.target.files) return;
      onDrop(event.target.files);
      event.target.value = "";
    },
    [onDrop]
  );

  const handleDrop = useCallback<React.DragEventHandler<HTMLDivElement>>(
    (event) => {
      event.preventDefault();
      setDragActive(false);
      if (event.dataTransfer.files?.length) {
        onDrop(event.dataTransfer.files);
      }
    },
    [onDrop]
  );

  const handleDragEnter = useCallback(() => setDragActive(true), []);
  const handleDragLeave = useCallback(() => setDragActive(false), []);

  const startUpload = useCallback(async () => {
    try {
      await upload();
    } catch (error) {
      console.error(error);
    }
  }, [upload]);

  const canUpload = files.some((file) => file.status === "pending") && !isUploading;
  const hasWorkspaceData = serverFiles.length > 0;
  const canRunAnalysis = hasWorkspaceData;

  const runAnalysis = useCallback(
    async (event?: FormEvent) => {
      event?.preventDefault();
      setIsAnalyzing(true);
      setAnalysisError(null);
      try {
        const response = await fetch("/api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title }),
        });

        if (!response.ok) {
          let message = response.statusText || "Analysis failed";
          try {
            const payload = await response.json();
            if (payload?.error) {
              message = payload.error;
            }
          } catch {
            // ignore JSON parse errors
          }
          throw new Error(message);
        }

        const payload = (await response.json()) as AnalysisResponsePayload;
        setAnalysis(payload);
      } catch (error) {
        console.error(error);
        setAnalysis(null);
        setAnalysisError(error instanceof Error ? error.message : "Analysis failed");
      } finally {
        setIsAnalyzing(false);
      }
    },
    [title]
  );

  const submitChatMessage = useCallback(
    async (message: string) => {
      const trimmed = message.trim();
      if (!trimmed || isChatting) {
        return;
      }
      if (!hasWorkspaceData) {
        setChatError("Upload data to start chatting.");
        return;
      }
      const userMessage: ChatMessage = {
        id: crypto.randomUUID(),
        role: "user",
        content: trimmed,
      };
      const history = [...chatMessages, userMessage].slice(-10).map((entry) => ({
        role: entry.role,
        content: entry.content,
      }));
      setChatMessages((prev) => [...prev, userMessage]);
      setChatInput("");
      setChatError(null);
      setIsChatting(true);
      try {
        const response = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: trimmed,
            history,
          }),
        });
        if (!response.ok) {
          let messageText = response.statusText || "Unable to answer the question.";
          try {
            const payload = await response.json();
            if (payload?.error) {
              messageText = payload.error;
            }
          } catch {
            // ignore
          }
          throw new Error(messageText);
        }
        const payload = (await response.json()) as ChatResponsePayload;
        setChatMessages((prev) => [
          ...prev,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: payload.answer,
            highlights: payload.highlights,
          },
        ]);
      } catch (error) {
        console.error(error);
        const messageText = error instanceof Error ? error.message : "Unable to answer the question.";
        setChatError(messageText);
        setChatMessages((prev) => [
          ...prev,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: messageText,
          },
        ]);
      } finally {
        setIsChatting(false);
      }
    },
    [chatMessages, hasWorkspaceData, isChatting],
  );

  const handleChatSubmit = useCallback(
    (event?: FormEvent) => {
      event?.preventDefault();
      void submitChatMessage(chatInput);
    },
    [chatInput, submitChatMessage],
  );

  const handlePromptClick = useCallback(
    (prompt: string) => {
      void submitChatMessage(prompt);
    },
    [submitChatMessage],
  );

  const topInsights = useMemo<InsightSummary[]>(() => {
    if (!analysis) return [];
    return [...analysis.report.insights]
      .sort((a, b) => b.priority - a.priority)
      .slice(0, 5);
  }, [analysis]);

  const promptSuggestions = useMemo(() => {
    if (!hasWorkspaceData) {
      return [];
    }
    const prompts = new Set<string>();
    const basePrompts = [
      "What metrics are trending upward?",
      "Where are we seeing the biggest risks?",
      "Which opportunities should we prioritize?",
    ];
    basePrompts.forEach((prompt) => prompts.add(prompt));

    if (analysis) {
      analysis.report.data_summaries.slice(0, 3).forEach((summary) => {
        const datasetName = summary.dataset.display_name;
        prompts.add(`Summarize the key metrics in ${datasetName}.`);
        if (summary.top_metrics.length > 0) {
          const metric = summary.top_metrics[0];
          prompts.add(`What does ${metric.column_name} tell us in ${metric.dataset_name}?`);
        }
      });
      analysis.report.insights.slice(0, 2).forEach((insight) => {
        prompts.add(`Explain ${insight.title}.`);
      });
    } else {
      serverFiles.slice(0, 3).forEach((name) => {
        const friendly = name
          .replace(/[-_]+/g, " " )
          .replace(/\.[^.]+$/, "")
          .trim();
        if (friendly.length > 0) {
          prompts.add(`Give me a quick summary of ${friendly}.`);
        }
      });
    }

    return Array.from(prompts).slice(0, 6);
  }, [analysis, hasWorkspaceData, serverFiles]);

  const clearAllData = useCallback(async () => {
    await clearServerFiles();
    resetLocal();
    setAnalysis(null);
    setAnalysisError(null);
    setChatMessages([]);
    setChatError(null);
    setChatInput("");
  }, [clearServerFiles, resetLocal]);

  return (
    <div className="app-shell">
      <header>
        <h1>Investor Deck Generator</h1>
        <p>Upload client spreadsheets, run automated analysis, and download a ready-to-present PowerPoint.</p>
      </header>
      <main>
        <section className="panel upload-panel">
          <h2>1. Upload source data</h2>
          <p className="panel-intro">
            Drop Excel or CSV files straight from the client hand-off. Each worksheet is profiled and rolled into the analysis pipeline.
          </p>
          <div
            className={`drop-area ${dragActive ? "drag-active" : ""}`}
            onDrop={handleDrop}
            onDragOver={(event) => event.preventDefault()}
            onDragEnter={handleDragEnter}
            onDragLeave={handleDragLeave}
          >
            <p>Drag & drop files here, or choose them manually.</p>
            <input type="file" multiple accept=".csv,.xls,.xlsx,.xlsm" onChange={handleFileInput} />
            <div className="drop-actions">
              <button type="button" onClick={startUpload} disabled={!canUpload}>
                {isUploading ? "Uploading..." : "Upload to workspace"}
              </button>
              <button type="button" className="link" onClick={clearAllData}>
                Clear all data
              </button>
            </div>
          </div>

          <div className="file-list">
            {files.map((file) => (
              <div className="file-item" key={file.id}>
                <div>
                  <strong>{file.file.name}</strong>
                  <div className={`status status-${file.status}`}>
                    {file.status === "uploaded" && "Ready"}
                    {file.status === "pending" && "Pending"}
                    {file.status === "uploading" && "Uploading"}
                    {file.status === "error" && (file.error ?? "Upload failed")}
                  </div>
                </div>
                {file.status !== "uploading" && (
                  <button type="button" className="link" onClick={() => removeLocal(file.id)}>
                    Remove
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="server-files">
            <h3>Datasets in workspace</h3>
            {serverFiles.length === 0 ? (
              <p className="muted">Upload at least one file to enable analysis.</p>
            ) : (
              <ul>
                {serverFiles.map((name) => (
                  <li key={name}>{name}</li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <section className="panel analysis-panel">
          <h2>2. Generate investor-ready deck</h2>
          <form onSubmit={runAnalysis} className="analysis-form">
            <label>
              Deck title
              <input
                type="text"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="Investor Update"
              />
            </label>
            <button type="submit" disabled={!canRunAnalysis || isAnalyzing}>
              {isAnalyzing ? "Running analysis..." : "Run analysis"}
            </button>
          </form>

          {analysisError && <div className="error-banner">{analysisError}</div>}

          {analysis ? (
            <div className="analysis-results">
              <div className="analysis-header">
                <div>
                  <h3>{analysis.report.title}</h3>
                  <p className="muted">Generated {new Date(analysis.generatedAt).toLocaleString()}</p>
                </div>
                <a className="download" href={analysis.deckPath} target="_blank" rel="noreferrer" download>
                  Download PowerPoint deck
                </a>
              </div>

              <section className="analysis-section">
                <h4>Top insights</h4>
                {topInsights.length === 0 ? (
                  <p className="muted">No insights could be derived from the uploaded data.</p>
                ) : (
                  <ol>
                    {topInsights.map((insight) => (
                      <li key={insight.title}>
                        <strong>{insight.title}</strong>
                        <p>{insight.description}</p>
                      </li>
                    ))}
                  </ol>
                )}
              </section>

              <section className="analysis-section">
                <h4>Recommendations</h4>
                {analysis.report.recommendations.length === 0 ? (
                  <p className="muted">No recommendations were generated.</p>
                ) : (
                  <ul>
                    {analysis.report.recommendations.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="analysis-section grid">
                <div>
                  <h4>Risks</h4>
                  {analysis.report.risks.length === 0 ? (
                    <p className="muted">No risks identified.</p>
                  ) : (
                    <ul>
                      {analysis.report.risks.map((risk) => (
                        <li key={risk}>{risk}</li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <h4>Opportunities</h4>
                  {analysis.report.opportunities.length === 0 ? (
                    <p className="muted">No opportunities identified.</p>
                  ) : (
                    <ul>
                      {analysis.report.opportunities.map((opportunity) => (
                        <li key={opportunity}>{opportunity}</li>
                      ))}
                    </ul>
                  )}
                </div>
              </section>

              <section className="analysis-section">
                <h4>Datasets profiled</h4>
                {analysis.report.data_summaries.length === 0 ? (
                  <p className="muted">No datasets detected.</p>
                ) : (
                  <ul>
                    {analysis.report.data_summaries.map((summary) => (
                      <li key={summary.dataset.display_name}>
                        <strong>{summary.dataset.display_name}</strong>
                        <span>
                          {summary.row_count} rows � {summary.column_count} columns � {summary.numeric_column_count} numeric
                        </span>
                        {summary.top_metrics.length > 0 && (
                          <MetricList metrics={summary.top_metrics.slice(0, 3)} />
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          ) : (
            <p className="muted">
              Run the analysis to generate a summary, risks & opportunities, and an investor-ready slide deck.
            </p>
          )}
        </section>

        <section className="panel chat-panel">
          <h2>3. Ask questions about your data</h2>
          <p className="panel-intro">
            Ask follow-up questions against the uploaded datasets and we'll surface relevant stats in real time.
          </p>
          <div className="chat-window">
            {chatMessages.length === 0 ? (
              <p className="muted">
                {hasWorkspaceData
                  ? "Start by asking about a metric, dataset, or insight."
                  : "Upload data to unlock the chat workspace."}
              </p>
            ) : (
              chatMessages.map((message) => (
                <div
                  key={message.id}
                  className={`chat-message ${message.role === "assistant" ? "chat-assistant" : "chat-user"}`}
                >
                  <div className="chat-bubble">
                    <p>{message.content}</p>
                    {message.highlights && message.highlights.length > 0 && (
                      <ul className="chat-highlights">
                        {message.highlights.map((highlight, index) => (
                          <li key={`${message.id}-highlight-${index}`}>{highlight}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
          {promptSuggestions.length > 0 && (
            <div className="chat-prompts">
              <span>Try:</span>
              <div className="chat-prompts-list">
                {promptSuggestions.map((prompt) => (
                  <button
                    type="button"
                    key={prompt}
                    className="chat-suggestion"
                    onClick={() => handlePromptClick(prompt)}
                    disabled={!hasWorkspaceData || isChatting}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}
          {chatError && <div className="error-banner">{chatError}</div>}
          <form className="chat-form" onSubmit={handleChatSubmit}>
            <input
              type="text"
              value={chatInput}
              onChange={(event) => setChatInput(event.target.value)}
              placeholder={hasWorkspaceData ? "Ask something like \"What is total revenue?\"" : "Upload files to start chatting"}
              disabled={!hasWorkspaceData || isChatting}
            />
            <button type="submit" disabled={!hasWorkspaceData || isChatting || chatInput.trim().length === 0}>
              {isChatting ? "Thinking..." : "Send"}
            </button>
          </form>
        </section>
      </main>
    </div>
  );
};

const MetricList = ({ metrics }: { metrics: MetricSummary[] }) => (
  <div className="metrics">
    {metrics.map((metric) => (
      <div className="metric" key={`${metric.dataset_name}-${metric.column_name}`}>
        <div className="metric-title">{metric.column_name}</div>
        <div className="metric-values">
          <span>Total {formatNumber(metric.total)}</span>
          <span>Avg {formatNumber(metric.average)}</span>
        </div>
        {metric.top_values.length > 0 && (
          <div className="metric-top">
            Top contributor {metric.top_values[0].label} ({formatNumber(metric.top_values[0].value)})
          </div>
        )}
      </div>
    ))}
  </div>
);

export default App;

