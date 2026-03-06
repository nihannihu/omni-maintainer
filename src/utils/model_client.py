import os
import time
import random
from google import genai
from google.genai import types
from google.genai.errors import APIError
from smolagents import Model
from smolagents.models import ChatMessage, MessageRole

class SmartModelClient(Model):
    """
    A wrapper around the Google GenAI client that implements automated
    3-tier model cascade with per-tier retries, exponential backoff,
    and mandatory rate-pacing to stay within Gemini Free Tier RPM limits.
    
    Cascade: Primary (best) → Secondary (fast) → Tertiary (lite fallback)
    """
    
    # Mandatory delay between LLM calls to stay under 15 RPM
    PACING_DELAY_SECONDS = 5
    
    def __init__(self, emit_callback=None):
        super().__init__()
        self.api_key = os.environ.get("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not set in environment.")
            
        self.client = genai.Client(api_key=self.api_key)
        self.primary_id = os.environ.get("PRIMARY_MODEL_ID", "gemini-2.5-flash")
        self.secondary_id = os.environ.get("SECONDARY_MODEL_ID", "gemini-2.0-flash")
        self.tertiary_id = "gemini-2.0-flash-lite"  # Last resort, always available
        self.emit_callback = emit_callback  # Optional WebSocket emitter
        
        # Build the ordered cascade of models
        self.model_cascade = [self.primary_id, self.secondary_id, self.tertiary_id]
        # Remove duplicates while preserving order
        seen = set()
        self.model_cascade = [m for m in self.model_cascade if not (m in seen or seen.add(m))]
        
        print(f"[SmartModelClient] Model cascade: {' -> '.join(self.model_cascade)}")
        print(f"[SmartModelClient] Rate pacing: {self.PACING_DELAY_SECONDS}s between calls")

    def _emit(self, message: str):
        """Emit a message to the WebSocket if callback is available."""
        print(message.encode('ascii', 'ignore').decode('ascii')) # Safe print for Windows
        if self.emit_callback:
            self.emit_callback(message)

    def generate(self, messages, stop_sequences=None, **kwargs) -> ChatMessage:
        """
        The main entry point for smolagents.
        Includes mandatory pacing delay to avoid burning RPM quota.
        """
        # --- MANDATORY PACING: 5s delay to stay under 15 RPM ---
        # This runs in a background thread (via asyncio.to_thread) so it
        # does NOT block the WebSocket event loop.
        self._emit(f"[API Rate Control] Enforcing {self.PACING_DELAY_SECONDS}000ms throttle for optimal quota utilization...")
        time.sleep(self.PACING_DELAY_SECONDS)
        
        # Convert smolagents messages to Gemini contents format
        contents = []
        for msg in messages:
            role = getattr(msg, "role", msg.get("role") if isinstance(msg, dict) else "user")
            content = getattr(msg, "content", msg.get("content") if isinstance(msg, dict) else "")
            gemini_role = "user" if role in ["user", "system"] else "model"
            contents.append(types.Content(
                role=gemini_role,
                parts=[types.Part(text=str(content))]
            ))
        
        text_output = self.generate_content_with_retry(contents)
        
        return ChatMessage(role=MessageRole.ASSISTANT, content=text_output)

    def generate_content_with_retry(self, contents, retries_per_model=3, **kwargs) -> str:
        """
        Cascading retry strategy:
        - Try each model in the cascade with retries_per_model attempts.
        - On 429/503, do escalating backoff (10s, 20s, 30s).
        - On quota exhaustion for a model, move to the next tier.
        - On 404 (model not found), immediately skip to next tier.
        """
        
        for tier_idx, model_id in enumerate(self.model_cascade):
            tier_label = ["PRIMARY", "SECONDARY", "TERTIARY"][min(tier_idx, 2)]
            self._emit(f"[Tier {tier_idx+1}/{len(self.model_cascade)}] Connecting to {model_id} ({tier_label})...")
            
            for attempt in range(retries_per_model):
                try:
                    print(f"[SmartModelClient] Calling {model_id} (Attempt {attempt+1}/{retries_per_model})...")
                    response = self.client.models.generate_content(
                        model=model_id,
                        contents=contents,
                        **kwargs
                    )
                    self._emit(f"[Model Response] {model_id} responded successfully")
                    return response.text
                    
                except APIError as e:
                    if e.code == 404:
                        self._emit(f"[Warning] {model_id} not available. Cascading to next tier...")
                        break
                    
                    if e.code in [429, 503]:
                        error_str = str(e).lower()
                        # If it's a Daily quota or hard limit, skip retrying and instantly cascade!
                        if "per day" in error_str or "daily" in error_str or "exhausted" in error_str and "minute" not in error_str:
                            self._emit(f"[Daily Quota Maxed] {model_id} is completely exhausted for today. Cascading instantly...")
                            break 
                            
                        # If it's just a per-minute speed limit, wait and retry
                        wait_time = min(10 * (attempt + 1), 30)
                        self._emit(f"[Rate Limit] {model_id} throttled. Cooling down {wait_time}s...")
                        time.sleep(wait_time)
                        continue
                    
                    self._emit(f"[API Error] {e.code} on {model_id}. Trying next tier...")
                    break
                    
                except Exception as e:
                    self._emit(f"[Error] {model_id}: {str(e)[:100]}. Trying next tier...")
                    time.sleep(3)
                    break
            
            print(f"[SmartModelClient] Exhausted {model_id}. Falling to next tier...")
                
        raise Exception(
            f"Failed to generate content. All {len(self.model_cascade)} model tiers exhausted: "
            f"{', '.join(self.model_cascade)}"
        )

