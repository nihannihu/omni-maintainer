import os
import sys
import json
import asyncio
from datetime import datetime
from typing import List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Ensure src is importable
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

app = FastAPI(title="Omni-Maintainer - Agent Observatory")

# ---------------------------------------------------------------------------
# WebSocket Connection Manager
# ---------------------------------------------------------------------------

class ConnectionManager:
    """Manages active WebSocket connections and broadcasts messages."""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    
    async def broadcast(self, message: str):
        """Send a message to ALL connected WebSocket clients."""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(json.dumps({
                    "timestamp": datetime.now().isoformat(),
                    "message": message
                }))
            except Exception:
                disconnected.append(connection)
        for conn in disconnected:
            self.disconnect(conn)

manager = ConnectionManager()

# ---------------------------------------------------------------------------
# Emit callback factory — bridges sync agent code to async WebSocket broadcast
# ---------------------------------------------------------------------------

_event_loop = None

def get_emit_callback():
    """
    Returns a synchronous callback function that the agent tools can call.
    It safely pushes messages to the async WebSocket broadcast.
    """
    def emit(message: str):
        global _event_loop
        if _event_loop and _event_loop.is_running():
            asyncio.run_coroutine_threadsafe(manager.broadcast(message), _event_loop)
    return emit

# ---------------------------------------------------------------------------
# REST Endpoints
# ---------------------------------------------------------------------------

class TriggerRequest(BaseModel):
    issue_number: int = 3
    mock: bool = False  # Internal flag: only used by QA tests

@app.post("/api/trigger-agent")
async def trigger_agent(req: TriggerRequest):
    """Triggers the agent loop in a background thread to avoid blocking the event loop."""
    global _event_loop
    _event_loop = asyncio.get_event_loop()
    
    if req.mock:
        # Mock mode: used only by automated QA tests to save Gemini quota
        asyncio.ensure_future(_run_mock_agent())
        return {"status": "mock_agent_started", "issue": req.issue_number}
    
    # Real mode: deploy the autonomous agent in a background thread
    asyncio.ensure_future(_run_real_agent(req.issue_number))
    return {"status": "agent_deployed", "issue": req.issue_number}

async def _run_mock_agent():
    """Simulates an agent run by emitting status messages with delays."""
    steps = [
        "🔄 Agent initialized. Starting autonomous workflow...",
        "🌿 Creating branch 'feat/issue-3-logging'...",
        "📂 Reading file: workspace_repo/src/controllers/authController.js",
        "✏️ Editing code: Adding console.log('Login endpoint hit')...",
        "📝 Running git diff to review changes...",
        "🚀 Committing and pushing to remote...",
        "🔗 Creating Pull Request on GitHub...",
        "✅ Agent workflow complete! PR opened successfully."
    ]
    for step in steps:
        await manager.broadcast(step)
        await asyncio.sleep(0.5)

async def _run_real_agent(issue_number: int):
    """Runs the real agent in a background thread using asyncio.to_thread."""
    emit = get_emit_callback()
    await manager.broadcast("🔄 Initializing autonomous agent...")
    
    try:
        from agent import create_agent
        agent = create_agent(emit_callback=emit)
        
        prompt = (
            f"Execute the tool get_github_issue for issue number {issue_number} immediately, "
            "then formulate a plan and execute it using your other tools. "
            "Follow your system prompt instructions exactly."
        )
        
        await manager.broadcast(f"📋 Sending prompt: {prompt}")
        
        # Run the blocking agent.run() in a separate thread 
        result = await asyncio.to_thread(agent.run, prompt)
        await manager.broadcast(f"✅ Agent completed editing phase. Result: {str(result)[:100]}...")
        
        # NUCLEAR OPTION: Deterministic PR Fallback
        await manager.broadcast(f"⚙️ Engaging Deterministic PR Fallback script...")
        pr_result = await asyncio.to_thread(force_publish_pr, issue_number)
        await manager.broadcast(pr_result)
        
    except Exception as e:
        await manager.broadcast(f"❌ Agent error: {str(e)}")

def force_publish_pr(issue_number: int) -> str:
    """Deterministically adds, commits, pushes, and creates a PR independent of LLM reasoning."""
    import subprocess
    import requests
    directory = "workspace_repo"
    
    token = os.environ.get("GITHUB_ACCESS_TOKEN")
    owner = os.environ.get("GITHUB_OWNER")
    repo = os.environ.get("GITHUB_REPO")
    
    if not token or not owner or not repo:
        return "❌ Error: Missing GITHUB configuration."
        
    try:
        # Check if anything changed
        status = subprocess.run(["git", "status", "--porcelain"], cwd=directory, capture_output=True, text=True)
        if not status.stdout.strip():
            return "❌ Deterministic PR Error: No files were actually modified by the agent."
            
        subprocess.run(["git", "add", "."], cwd=directory, check=True)
        subprocess.run(["git", "commit", "-m", f"Auto-fix for Issue #{issue_number}"], cwd=directory, check=True)
        
        # Setup branch
        branch_name = f"auto-fix/issue-{issue_number}"
        subprocess.run(["git", "checkout", "-b", branch_name], cwd=directory)
        
        # Push 
        remote_url = f"https://{token}@github.com/{owner}/{repo}.git"
        push_result = subprocess.run(["git", "push", "-f", "--set-upstream", remote_url, branch_name], cwd=directory, capture_output=True, text=True)
        
        if push_result.returncode != 0:
            return f"❌ Push failed: {push_result.stderr.replace(token, '[REDACTED]')}"
            
        # Post PR
        url = f"https://api.github.com/repos/{owner}/{repo}/pulls"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        data = {
            "title": f"Auto-fix: Issue #{issue_number}",
            "body": f"This PR was automatically generated by the autonomous agent deterministic fallback to resolve issue #{issue_number}.",
            "head": branch_name,
            "base": "main"
        }
        
        resp = requests.post(url, headers=headers, json=data)
        if resp.status_code == 201:
            return f"🌟 SUCCESS: Pull Request opened forcefully! URL: {resp.json().get('html_url')}"
        elif resp.status_code == 422:
             return "✅ SUCCESS: PR opened forcefully, but already exists for this branch."
        else:
            return f"❌ HTTP {resp.status_code} creating Pull Request: {resp.text}"
            
    except Exception as e:
        return f"❌ Fatal Python error in fallback PR script: {str(e)}"

# ---------------------------------------------------------------------------
# WebSocket Endpoint
# ---------------------------------------------------------------------------

@app.websocket("/ws/agent-stream")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Keep the connection alive; we only send, but listen for pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# ---------------------------------------------------------------------------
# Static file serving
# ---------------------------------------------------------------------------

@app.get("/")
async def serve_frontend():
    """Serves the prototype frontend HTML."""
    html_path = os.path.join(os.path.dirname(__file__), "..", "public", "index.html")
    return FileResponse(html_path)

# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
