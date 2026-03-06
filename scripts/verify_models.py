import os
import sys
from google import genai
from google.genai import types

def load_env():
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    if "=" in line:
                        key, value = line.split("=", 1)
                        os.environ[key.strip()] = value.strip()
    else:
        print("Warning: .env file not found.")

def verify_models():
    print("Initializing Model Access Verification...")
    load_env()
    
    api_key = os.environ.get("GEMINI_API_KEY")
    primary_id = os.environ.get("PRIMARY_MODEL_ID")
    secondary_id = os.environ.get("SECONDARY_MODEL_ID")

    if not api_key:
        print("\033[91m\033[1mFAILED: GEMINI_API_KEY not found in environment.\033[0m")
        sys.exit(1)

    try:
        client = genai.Client(api_key=api_key)
        
        # We look for standard models
        print("Fetching accessible models from Gemini API...")
        models_iterator = client.models.list()
        
        available_model_names = []
        for m in models_iterator:
             # The API usually prefixes names with 'models/'. We'll strip it for easy checking.
             name = m.name.replace("models/", "")
             available_model_names.append(name)
             
        primary_found = primary_id in available_model_names
        secondary_found = secondary_id in available_model_names

        print(f"\nChecking Primary Model: {primary_id}")
        if primary_found:
             print("\033[92m[OK] Primary model is accessible.\033[0m")
        else:
             print(f"\033[93m[WARNING] Primary model ({primary_id}) not found in your access list.\033[0m")
             print("Consider falling back to a stable version like: gemini-2.5-pro")

        print(f"\nChecking Secondary Model: {secondary_id}")
        if secondary_found:
             print("\033[92m[OK] Secondary model is accessible.\033[0m")
        else:
             print(f"\033[93m[WARNING] Secondary model ({secondary_id}) not found in your access list.\033[0m")
             print("Consider falling back to a stable version like: gemini-2.5-flash")

        if primary_found and secondary_found:
             print("\n\033[92m\033[1mVERIFICATION PASSED: All specified models are ready for use.\033[0m")
             sys.exit(0)
        else:
             print("\n\033[93m\033[1mVERIFICATION COMPLETE: Some models missing. Check API Key permissions or update .env IDs.\033[0m")
             # We exit 0 so it doesn't break CI, just warns
             sys.exit(0)

    except Exception as e:
        print(f"\n\033[91m\033[1mAPI Error during verification: {e}\033[0m")
        sys.exit(1)

if __name__ == "__main__":
    verify_models()
