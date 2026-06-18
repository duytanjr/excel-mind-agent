# 📊 ExcelMind Agent — AI-Powered Excel Analysis & Reporting Platform

An intelligent multi-agent system that automatically analyzes Excel spreadsheets, detects business risks, generates professional reports (PDF/Word/Excel), and provides an interactive AI Business Analyst chatbot — all powered by LLM reasoning and a secure code execution sandbox.

## ✨ Key Features

### 🤖 AI Chat Agent (Interactive Q&A)
- **ReAct Reasoning Loop** — The AI autonomously plans, writes Python code, executes it in a sandboxed environment, observes results, and iterates until it produces a final answer.
- **Dynamic Chart Generation** — Ask questions in natural language (Vietnamese supported) and receive interactive Plotly charts rendered directly in the browser.
- **Secure Code Sandbox** — All AI-generated code is validated via AST (Abstract Syntax Tree) analysis before execution. Dangerous operations (`import`, `os`, `eval`, `exec`, `subprocess`) are blocked at the syntax level.
- **Tiered Memory System** — Short-term chat history, long-term compressed summaries, and scratchpad memory for self-correction within a single reasoning loop.

### 📈 Automated Analysis Pipeline (Multi-Agent)
- **Data Profiling** — Automatic detection of column types, missing values, duplicate rows, and data quality scoring.
- **Anomaly Detection** — Machine Learning-based outlier detection using Isolation Forest with business-context explanations in Vietnamese.
- **Business Risk Scanner (BA Engine)** — Automatically identifies revenue decline trends, negative profit margins, and generates root-cause analysis with actionable recommendations via LLM.
- **Smart Excel Handling** — Automatic merged cell unmerging, forward-fill propagation, and multi-sheet PK/FK relationship discovery.

### 📄 Report Generation
- **PDF** — Professional reports with cover page, headers, footers, and embedded charts via WeasyPrint.
- **Word (DOCX)** — Editable reports with structured sections and data tables.
- **Smart Excel (XLSX)** — Cleaned and formatted workbooks with auto-filters and conditional formatting.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (React + Vite)                   │
│         Interactive Dashboard & AI Chat Interface            │
└──────────────────────────┬──────────────────────────────────┘
                           │ REST API
┌──────────────────────────▼──────────────────────────────────┐
│                  Backend (FastAPI + Python)                   │
│                                                              │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────┐  │
│  │  Chat Agent  │  │  BA Engine   │  │  Analysis Pipeline │  │
│  │  (ReAct +    │  │  (Risk Scan  │  │  (Data Profiler +  │  │
│  │   Sandbox)   │  │  + LLM)      │  │   Chart Gen +      │  │
│  │              │  │              │  │   Report Writer)    │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬───────────┘  │
│         │                 │                    │              │
│  ┌──────▼─────────────────▼────────────────────▼───────────┐ │
│  │              Groq API (Llama 3.3 70B)                   │ │
│  │         Only metadata & questions sent to LLM           │ │
│  │         Raw data stays on local server                  │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                              │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────┐  │
│  │   SQLite     │  │  Pandas      │  │  PandasSandbox     │  │
│  │   Database   │  │  Sandbox     │  │  (AST-secured      │  │
│  │              │  │              │  │   code execution)   │  │
│  └─────────────┘  └──────────────┘  └────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** (for frontend)
- **Groq API Key** (free at [console.groq.com](https://console.groq.com))

### 1. Clone & Setup Backend

```bash
git clone https://github.com/your-username/excel-mind-agent.git
cd excel-mind-agent

# Create virtual environment
python -m venv .venv
source .venv/bin/activate    # macOS/Linux
# .\.venv\Scripts\Activate.ps1  # Windows

# Install Python dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and add your **Groq API Key**:
```env
GROQ_API_KEY=gsk_your_key_here
```

### 3. Start Backend Server

```bash
uvicorn backend.app.main:app --reload --port 8000
```
API docs available at: [http://localhost:8000/docs](http://localhost:8000/docs)

### 4. Start Frontend (New Terminal)

```bash
cd frontend
npm install
npm run dev
```
Open browser: [http://localhost:5173](http://localhost:5173)

### 5. Login & Upload

- Click **"Developer Mode"** to bypass authentication (for local development).
- Upload any `.xlsx` file and click **"Bắt đầu Phân Tích"** to run the full analysis pipeline.
- Switch to **"Trò chuyện cùng AI BA"** tab to interact with the AI chatbot.

## 📁 Project Structure

```
excel-mind-agent/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI application entry point
│   │   ├── config.py               # Environment configuration (Pydantic Settings)
│   │   ├── agents/
│   │   │   ├── orchestrator.py     # LangGraph multi-agent workflow (5 agents)
│   │   │   └── chat_agent.py       # ReAct chat agent with sandbox integration
│   │   ├── api/routes/
│   │   │   ├── chat.py             # POST /api/v1/chat — AI Q&A endpoint
│   │   │   ├── analyze.py          # POST /api/v1/analyze — Analysis pipeline
│   │   │   ├── upload.py           # POST /api/v1/upload — File upload
│   │   │   ├── report.py           # GET /api/v1/report — Report download
│   │   │   └── auth.py             # Authentication (JWT + SQLite)
│   │   ├── services/
│   │   │   ├── data_profiler.py    # Data profiling & anomaly detection (ML)
│   │   │   ├── business_analyst.py # BA risk scanner + LLM narrative
│   │   │   ├── excel_parser.py     # Smart Excel reader (merged cell handling)
│   │   │   └── pdf_generator.py    # PDF/DOCX/XLSX report generation
│   │   ├── tools/
│   │   │   └── sandbox.py          # AST-secured Python code sandbox
│   │   ├── prompts/
│   │   │   └── chat_prompts.py     # System prompts for chat agent
│   │   ├── models/
│   │   │   ├── orm.py              # SQLAlchemy ORM models
│   │   │   └── schemas.py          # Pydantic request/response schemas
│   │   └── db/
│   │       ├── session.py          # Database session management
│   │       └── init_db.py          # Auto-create tables on startup
│   └── tests/                      # Unit tests
├── frontend/
│   ├── src/
│   │   ├── App.tsx                 # Main React application
│   │   ├── components/
│   │   │   ├── ChatWorkspace.tsx   # AI chat interface with Plotly rendering
│   │   │   ├── RiskWarnings.tsx    # Business risk display component
│   │   │   ├── MetricGrid.tsx      # Dashboard metrics
│   │   │   ├── DragDropUploader.tsx# File upload with drag & drop
│   │   │   └── AuthOverlay.tsx     # Login/register overlay
│   │   └── services/
│   │       └── api.ts              # Axios API client
│   ├── package.json
│   └── vite.config.ts
├── .env.example                    # Environment template (safe to commit)
├── requirements.txt                # Python dependencies
├── pyproject.toml                  # Project metadata
├── docker-compose.yml              # Docker services config
├── Dockerfile                      # Container build config
└── README.md
```

## 🔑 Key Technologies

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | React 18 + TypeScript + Vite | Interactive SPA dashboard |
| **Backend** | FastAPI + Python 3.11 | REST API server |
| **AI Framework** | LangChain + LangGraph | Agent orchestration |
| **LLM Provider** | Groq (Llama 3.3 70B) | Natural language reasoning |
| **Data Processing** | Pandas + NumPy + scikit-learn | Analysis & ML outlier detection |
| **Visualization** | Plotly (Python + JS) | Interactive charts |
| **Database** | SQLite + SQLAlchemy | User sessions & chat history |
| **Security** | AST validation + JWT | Code sandbox & authentication |
| **Reports** | WeasyPrint + python-docx + openpyxl | PDF/Word/Excel generation |

## 🔒 Security Design

The system implements a **3-layer security model** for the AI code sandbox:

1. **AST Node Blocking** — Parses code into an Abstract Syntax Tree and rejects any `Import`, `ImportFrom`, `Try`, `With` nodes.
2. **Name Blacklisting** — Blocks dangerous identifiers: `os`, `sys`, `eval`, `exec`, `open`, `subprocess`, `requests`, etc.
3. **Sandboxed Execution** — Code runs with restricted `__builtins__` (only safe math/data functions) and pre-loaded data variables.

**Data Privacy**: Raw Excel data never leaves the local server. Only column names (metadata) and user questions are sent to the LLM API.

## 📊 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/upload` | Upload Excel file |
| `POST` | `/api/v1/analyze/{upload_id}` | Start analysis pipeline |
| `GET` | `/api/v1/analyze/{analysis_id}/status` | Check analysis progress |
| `GET` | `/api/v1/report/{analysis_id}?format=pdf` | Download report (pdf/docx/xlsx) |
| `POST` | `/api/v1/chat` | Chat with AI Business Analyst |
| `POST` | `/api/v1/chat/sandbox/run` | Direct sandbox code execution |

## 🧪 Development

```bash
# Run tests
pytest backend/tests/ -v

# Format code
black backend/

# Type checking
mypy backend/app/
```

## 📝 License

MIT License — see [LICENSE](LICENSE) for details.

## 👥 Team

Built as an academic project at **Ho Chi Minh City University of Information Technology (PTIT)** for the AI Agent course.
