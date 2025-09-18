# AI Analyst & Presentation Generator

This proof-of-concept ingests spreadsheets stored in the data/ directory and produces a corporate-ready PowerPoint deck summarising key findings, risks, opportunities, and recommended actions.

## Getting Started
1. Create and activate a Python 3.10+ environment.
2. Install dependencies:
   `ash
   pip install -r requirements.txt
   `
3. Place Excel or CSV files in the data/ directory.
4. Generate a deck:
   `ash
   python -m agent.cli --data-dir data --output analysis.pptx --title "Quarterly Insights"
   `

Pass --template path/to/template.pptx to apply a custom slide master.

## Output
The script produces a .pptx deck containing:
- Title and agenda
- Data coverage overview
- Up to six key findings with charts or metric tables
- Risks, opportunities, and recommendations
- Appendix referencing each input dataset

Every slide includes speaker notes to support presenters.
