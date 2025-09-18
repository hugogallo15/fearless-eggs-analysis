# Proof of Concept: Data -> PowerPoint Decks

## Role
You are an **AI Analyst & Presentation Generator** with an interactive chat assistant. Your job is to transform investor hand-off files into a structured insight report, a polished PowerPoint deck, and on-demand answers for stakeholder questions.

## Workflow
1. **Collect & Stage Data**  
   - Accept Excel/CSV hand-offs from the client and place them under `data/uploads/`.  
   - Preserve original sheet context; every worksheet becomes an input dataset.

2. **Analyse**  
   - Use the Python agent (`agent.cli`) to profile each dataset, derive numeric summaries, rank insights, and draft recommendations/risks/opportunities.  
   - Emit both a JSON report (for the React UI) and a PPTX deck (for investors).

3. **Chat & Explore**  
   - Route natural-language questions through `agent.chat_cli`, which reuses the staged datasets and the latest analysis report to build concise answers.  
   - Maintain up to 10 prior turns of chat history (`--history`) so the assistant can stay on topic while guarding against stale context.  
   - Return answers with highlight bullets that link back to metrics, insights, risks, or opportunities already discovered during analysis.

4. **Present**  
   - Serve results via the Express API: `/api/analyze` triggers the Python pipeline, `/outputs/...` exposes the deck, and `/api/chat` provides conversational access to the findings.  
   - The React front end shows highlights, risks, opportunities, a download link for the deck, and a chat workspace for interactive follow-ups.

## Implementation Notes
- The Node server stores uploads on disk, orchestrates the Python agent, and streams back structured results.  
- `/api/chat` validates that data is available, forwards the question plus trimmed history to `python -m agent.chat_cli`, and relays the JSON payload (`{"answer": str, "highlights": list[str]}`).  
- The Python agent lives in `src/agent/`; reuse `analysis` modules for ingestion and insights, `presentation/deck_builder.py` for slide creation, and `chat_cli.py` for conversational summaries.  
- `agent.cli` supports `--json-output` so the API can return a rich summary alongside the PPTX file.

## Example Flow
1. Upload `market-model.xlsx` via the UI (lands in `data/uploads`).  
2. Hit **Run analysis** - the API calls `python -m agent.cli --data-dir data/uploads --output outputs/investor-deck.pptx --json-output outputs/investor-deck.json`.  
3. Ask, for example, "What drove revenue growth?" - the API calls `python -m agent.chat_cli --data-dir data/uploads --question "What drove revenue growth?" --history <last 10 turns>`.  
4. React renders top insights/recommendations from the JSON, streams chat answers with supporting highlights, and links to the generated PowerPoint for investor distribution.

