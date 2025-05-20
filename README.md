## Overview
Magi is an asynchronous, agent-driven pipeline for ingesting, validating, downloading, indexing, and summarizing academic references (ArXiv & SSRN) into a PostgreSQL-backed vector knowledge base. It is designed to automate research workflows using LLM and embedding agents, Playwright scraping, and structured data models.

## Key Features
- **Retrieval & Validation**
  - Fetch and validate paper metadata via Google search and repository-specific checks
  - Correct original references and append new related entries
- **PDF Downloading & Indexing**
  - Concurrent or sequential download of verified PDF files
  - Text extraction and chunked embedding into a PgVector database
- **Knowledge Base & RAG**
  - Custom `KnowledgeBase` for PDF/URL/TXT ingestion, chunking, and duplicate handling
  - Vector-retrieval search agent for RAG applications
- **Summarization & Review**
  - Auto-summarize abstracts to store in a separate `verified_references` table
  - Code‐review tool (`code_reviewer.py`) to introspect and evolve project structure

## Project Structure
```
├── bookman.py                # Periodic snapshot of reference counts
├── code_reviewer.py          # Agent-based code evolution
├── editor.py                 # Validate/fill unverified or empty-URL references
├── indexer.py                # PDF indexing into vector DB
├── knowledge_base.py         # Core document ingestion & embedding
├── llm_agents.py             # Agent setup for search & structured output
├── main.py                   # Task orchestration & graceful shutdown
├── models.py                 # SQLAlchemy ORM definitions
├── reference_service.py      # Async loaders & upserts for Reference table
├── response_models.py        # Pydantic schemas for structured outputs
├── retriever.py              # RAG reference fetcher & saver
├── runner_repository.py      # Concurrency/sequential verifier & downloader
├── scout.py                  # Playwright-driven Google search
├── repos/                    # Repository clients for ArXiv and SSRN
│   ├── arxiv.py              # Arxiv verifier & downloader
│   ├── ssrn.py               # SSRN verifier & downloader
│   └── repository_base.py    # Abstract base for repository logic
└── utils/                    # Helper modules (logging, HTTP, text, PDF, URL)
```

## Prerequisites
- Python 3.11+
- PostgreSQL with `pgvector` extension
- OpenAI API key
- Google Playwright dependencies
- Environment variables:
  - `POSTGRES_CONNECTION`
  - `OPENAI_API_KEY`
  - (Optional) `.env`, `.env.dev`

## Installation
1. Clone repository  
   ```bash
   git clone https://github.com/your-org/magi.git
   cd magi
   ```
2. Install dependencies  
   ```bash
   pip install -r requirements.txt
   playwright install
   ```
3. Prepare database  
   ```bash
   psql $POSTGRES_CONNECTION -c "CREATE EXTENSION IF NOT EXISTS vector;"
   ```

## Configuration
- Copy `.env.example` to `.env` and adjust your database URL and API keys.
- Exclude secrets via `.gitignore` (`.env`, `.env.dev`).

## Usage
Run the orchestrator to start all tasks (retrieval, verification, download, indexing, summarization, monitoring):
```bash
python main.py
```
Or execute individual scripts:
```bash
python bookman.py             # Snapshot counts
python editor.py              # Fix unverified/empty-URL refs
python indexer.py             # Index PDFs
python retriever.py           # Add new references via RAG
python runner_repository.py   # Verify/download by repo
```

## Contribution
1. Fork and branch  
2. Write tests for new features  
3. Submit a pull request with descriptive changes

## License
Licensed under the MIT License. See [LICENSE](LICENSE) for details.
