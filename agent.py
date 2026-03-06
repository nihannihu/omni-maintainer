import os
import sys
import functools

# Add src to python path so we can import our model client if needed
sys.path.append(os.path.join(os.path.dirname(__file__), "src"))
from smolagents import CodeAgent, tool as smolagent_tool
from fetch_module import get_github_issue
from tools.file_tools import search_codebase, read_file, edit_code
from utils.model_client import SmartModelClient


# ---------------------------------------------------------------------------
# Task-specific instructions APPENDED to the default CodeAgent prompt.
# We NEVER replace the default prompt — it contains critical code-block 
# formatting rules that the LLM needs to execute tools properly.
# ---------------------------------------------------------------------------
AGENT_INSTRUCTIONS = """
CRITICAL INSTRUCTION: You are an autonomous execution agent, not a chatbot.
You CANNOT fix bugs by just describing the fix in text. You MUST call tools using code.

Your ultimate goal is to complete this workflow:
1. get_github_issue -> 2. read_file -> 3. edit_code -> 4. final_answer.

⚠️ EXTREMELY IMPORTANT: DO NOT WRITE A SINGLE SCRIPT THAT CALLS ALL TOOLS AT ONCE! ⚠️
Because you need to read the output of `read_file` to know the exact `old_snippet` to put in `edit_code`, you CANNOT call them in the same step.
You MUST execute exactly ONE tool per step. 
Example of a CORRECT single step:
```python
result = read_file('workspace_repo/src/controllers/authController.js')
print(result)
```
After you print the result, STOP and wait for the Observation to come back before writing your next tool call in the next step.
If you call `edit_code` without first reading the file and waiting for the observation, you will fail.

MANDATORY WORKFLOW RULES: Your ONLY job is to edit the code to fix the issue. Once the code is edited, exit and finish your run by calling final_answer. You do not need to create a pull request or commit changes. Do not output raw python code as your final answer. Call the local tools to edit the code, then call final_answer.

IMPORTANT: All file paths are relative to the project root. The codebase lives in 'workspace_repo/'.
This is a Node.js project. Key file: 'workspace_repo/src/controllers/authController.js'.
Do NOT guess Python files. Do NOT invent file paths.

SEARCH EFFICIENCY: When using search_codebase, always use SINGLE keywords like 'password' or 'auth'.
""".strip()


def _wrap_tool_with_emit(tool_instance, emit_callback):
    """
    Safely wraps the forward method of a smolagents.Tool to emit WebSocket messages 
    without breaking the Tool's internal name, description, and inputs metadata.
    """
    original_forward = tool_instance.forward
    tool_name = tool_instance.name

    @functools.wraps(original_forward)
    def wrapper(*args, **kwargs):
        arg_summary = ", ".join(
            [repr(a)[:80] for a in args] + [f"{k}={repr(v)[:80]}" for k, v in kwargs.items()]
        )
        emit_callback(f"[TOOL START] Calling tool: {tool_name}({arg_summary})")
        
        try:
            result = original_forward(*args, **kwargs)
        except Exception as e:
            error_msg = f"Error in {tool_name}: {str(e)}"
            emit_callback(f"[TOOL ERROR] {error_msg}")
            return error_msg
        
        if result is None:
            result = f"Warning: {tool_name} returned no output."
            
        result = str(result)
        result_preview = result[:200].replace('\n', ' ')
        emit_callback(f"[TOOL SUCCESS] {tool_name} returned: {result_preview}")
        return result

    tool_instance.forward = wrapper


def create_agent(emit_callback=None):
    """
    Initializes and returns the autonomous backend developer agent.
    
    Uses CodeAgent which forces the LLM to write executable Python code
    to call tools. The default system prompt contains critical code-block
    formatting rules — we APPEND our instructions, never replace them.
    
    Args:
        emit_callback: Optional callable(str) that receives real-time status messages.
                       Used by the WebSocket server to stream agent actions to the UI.
    """
    
    # We use our custom SmartModelClient which handles Gemini fallback natively
    # Pass emit_callback so rate-control messages stream to the UI
    model = SmartModelClient(emit_callback=emit_callback)
    
    # Collect tools
    all_tools = [
        get_github_issue, search_codebase, read_file, edit_code
    ]
    
    # If an emit_callback is provided, wrap each tool to broadcast its usage
    if emit_callback:
        for t in all_tools:
            _wrap_tool_with_emit(t, emit_callback)
    
    # Use CodeAgent — the LLM must write Python code to call tools.
    # This prevents the model from just "describing" what it would do.
    # CRITICAL: We do NOT replace the system prompt. We APPEND our instructions
    # so the default code-block formatting rules    # Configure the tool-calling agent
    agent = CodeAgent(
        tools=all_tools,
        model=model,
        add_base_tools=False,
        max_steps=15,
        code_block_tags="markdown"
    )
    
    # APPEND our task instructions to the EXISTING default prompt.
    agent.prompt_templates["system_prompt"] += f"""

{AGENT_INSTRUCTIONS}

CRITICAL RE-ACT LOOP RULES:
1. Every single step MUST contain exactly ONE ```python code block.
2. Do NOT just output conversational text. If you want to say something, print() it inside the code block.
3. If you have successfully completed the task (e.g. created the pull request), you MUST call the `final_answer` tool inside your python code block. Do NOT just say "I'm done". You are trapped in a loop until you call `final_answer(result)`.
4. You MUST call exactly ONE tool per step so you can observe the result. Do NOT write a script that calls multiple tools at once.
5. You MUST explicitly `print()` the result of every tool call! If you assign it to a variable without printing, you will receive `Out: None` and the agent will fail. Example: `print(read_file(...))`
"""
    return agent

if __name__ == "__main__":
    print("Agent initialized successfully.")


