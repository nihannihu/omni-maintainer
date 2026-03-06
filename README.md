# Omni-Maintainer 🤖🚀
### An autonomous, API-resilient AI engineer that hunts bugs and opens Pull Requests.

> *"Stop manually fixing repetitive bugs. Omni-Maintainer turns your GitHub Issues page into a self-healing pipeline. From the founder of Omni-IDE, we present a tool that doesn't just suggest code—it executes it."*

Omni-Maintainer is an advanced autonomous agent designed to maintain codebases with minimal human intervention. It fetches GitHub issues, analyzes local source code, applies semantic fixes, and ensures code is contributed back via a robust, deterministic PR workflow.

---

## ✨ Key Features

- **📺 Real-Time Observation Dashboard**: A high-performance WebSocket-driven frontend that streams every thought, tool call, and git operation from the agent directly to your browser.
- **🧠 Autonomous Semantic Mutation**: Powered by Gemini 2.x, the agent parses codebase context and applies precise, multi-occurrence code replacements using the `edit_code` tool.
- **⚡ Deterministic PR Fallback**: A "Nuclear Option" execution layer that takes over after code mutation to guarantee Git commits and GitHub Pull Requests are opened, even if the LLM encounters reasoning limits.
- **🛡️ API Resilience**: Intelligent `SmartModelClient` featuring a 3-tier model cascade, 15 RPM safety throttling, and automated fallback between Gemini Flash models to handle daily quota limits gracefully.
- **🔍 Sequential ReAct Loop**: Strict execution rules ensure the agent reads, plans, and verifies every step before proceeding, preventing hallucinations and logic errors.

---

## 🛠️ System Architecture

The system is built as a three-tier autonomous bridge:

1.  **Observatory (Frontend)**: A modern HTML/Tailwind/JS interface that maintains a persistent WebSocket connection to the backend for live execution logs.
2.  **Orchestrator (Backend)**: Fast API server that manages the `CodeAgent` lifecycle and hosts the **Deterministic PR Fallback** autopilot script.
3.  **The Agent (Brain)**: A Python-based `smolagents` implementation that leverages Large Language Models to interact with the local filesystem and remote GitHub APIs.

---

## 🚀 Getting Started

### 1. Clone the Environment
Ensure you have the `workspace_repo` (the target repository) placed as a subdirectory in the root.

### 2. Install Dependencies
```bash
pip install smolagents google-generativeai fastapi uvicorn websockets pydantic python-dotenv requests
```

### 3. Configure `.env`
Create a `.env` file in the root with the following keys:
```env
GITHUB_ACCESS_TOKEN=your_github_token
GITHUB_OWNER=your_github_username
GITHUB_REPO=your_target_repo_name
GEMINI_API_KEY=your_gemini_api_key
PRIMARY_MODEL_ID=gemini-2.5-flash
SECONDARY_MODEL_ID=gemini-1.5-flash
```

### 4. Launch the Observatory
```bash
python -m uvicorn src.server:app --host 0.0.0.0 --port 8000
```
Then navigate to **http://localhost:8000** to start deploying the agent!

---

## 🏗️ Technical Stack
- **Language**: Python 3.10+
- **Agent Framework**: `smolagents` (HuggingFace)
- **Model Client**: Google Generative AI (Gemini 1.5/2.0/2.5)
- **Backend**: FastAPI & Uvicorn
- **Frontend**: Vanilla JS, HTML5, Tailwind CSS
- **VCS**: Git & GitHub API
