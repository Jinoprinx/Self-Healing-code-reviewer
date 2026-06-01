# 🤖 Self-Healing Code Reviewer

An autonomous multi-agent AI system that audits GitHub Pull Requests against style guidelines stored in a Chroma DB vector database, generates self-healing suggestions, automatically drafts `pytest` unit test files, and provides a premium Next.js glassmorphic dashboard for Human-in-the-Loop review and approval.

---

## 🏗️ Architecture & Flow

The application consists of three main components:
1. **LangGraph Agent Engine**: A stateful workflow orchestrator containing:
   - **Style Auditor Node**: Embeds modified code blocks and queries Chroma DB using semantic search to find similar coding standard violations, suggesting inline patches.
   - **Pytest Generator Node**: Inspects files, generates comprehensive pytest test suites for new logic, and saves them.
2. **FastAPI Backend (Port 8001)**: Intercepts GitHub pull request webhooks, executes the LangGraph pipeline in the background, serves dashboard KPI analytics, and handles human-in-the-loop action requests.
3. **Next.js Dashboard UI (Port 3002)**: A Cyber-Indigo glassmorphic control center where developers approve/reject code fixes and tests before they are pushed back to the Git branch.

```mermaid
graph TD
    A[GitHub Webhook / CLI Sandbox] -->|POST /webhook| B[FastAPI Backend:8001]
    B -->|Triggers Background Task| C[LangGraph Orchestrator]
    C -->|Node 1: Auditor| D[Query Chroma DB Vector Store]
    D -->|Pep8, Security, Concurrency Guidelines| C
    C -->|Node 2: Pytest Writer| E[Generate Unit Test Code]
    C -->|Save State| F[SQLite / PostgreSQL DB]
    
    G[Next.js Dashboard:3002] -->|GET /api/prs| F
    G -->|Interactive Side-by-Side Diff UI| H[Review & Approve Suggestions]
    H -->|POST /api/prs/:id/apply| B
    B -->|Commit Fixes & Tests| I[GitHub Repository Branch]
```

---

## ⚡ Key Features

- **Semantic Style Auditor**: Queries vector embeddings of code files against PEP8, SQL injection security, and async guidelines.
- **Zero-Dependency Vector Store**: Utilizes a custom `HashEmbeddingFunction` in Chroma DB for zero-config local lookups, bypassing compiling/download weight constraints on Windows environments.
- **Human-In-The-Loop (HITL) Gateway**: A beautiful glassmorphic visual ledger allowing developers to preview code diffs side-by-side, add custom feedback comments, approve changes, and commit files.
- **Automated Pytest Generation**: Dynamically writes corresponding tests for changed components and posts them to the dashboard queue.

---

## 🛠️ Port Mapping & Development Configuration

To prevent conflicts with existing systems:
- **FastAPI API Server**: Port `8001`
- **Next.js Dev Server**: Port `3002`

---

## 🚀 How to Run Locally

### 1. Backend API Server Setup

Ensure your virtual environment is active, then initialize the backend API:

```bash
# Set environment variables (optional, fallback defaults to demo mode)
# Copy .env.example -> .env

# Run CLI Simulation (Seeding databases & checking graph node execution)
python scripts/simulate_review.py

# Start the FastAPI Server (Port 8001)
python -m reviewer.main
```

### 2. Next.js Frontend Dashboard Setup

Install front-end packages and run the Next.js development server:

```bash
# Navigate to the dashboard directory
cd dashboard

# Install dependencies
npm install

# Start Next.js development server (Port 3002)
npm run dev
```

Open [http://localhost:3002](http://localhost:3002) in your browser to explore the dashboard.

---

## 🧪 Running Tests

Confirm database schema migrations and Chroma DB vector rules indexing run cleanly by executing:

```bash
pytest tests/test_foundation.py
```
