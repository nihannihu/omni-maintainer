import os
from smolagents import tool

@tool
def search_codebase(query: str, directory: str = ".") -> str:
    """
    Searches the local codebase for a specific text query, acting like a 'grep' command.
    Use this to find where specific functions, classes, or keywords are located.
    It automatically ignores common generated or binary directories like .git and node_modules.
    
    Args:
        query: The specific string to search for (e.g., 'password', 'login', 'function auth').
        directory: The root directory to start searching from. Defaults to the current directory ('.').
        
    Returns:
        A formatted string listing the file paths, line numbers, and the specific text that matched the query.
        Returns a descriptive error string if the directory doesn't exist or if no matches are found.
    """
    if not os.path.exists(directory):
        return f"Error: The directory '{directory}' does not exist."
        
    ignored_dirs = {'.git', 'node_modules', '__pycache__', 'venv', 'env', '.venv', '.next', 'dist', 'build'}
    ignored_extensions = {'.pyc', '.pyo', '.png', '.jpg', '.jpeg', '.gif', '.mp4', '.pdf', '.zip', '.gz', '.tar', '.lock'}
    
    results = []
    
    # We want to limit matches so we don't overwhelm the LLM context window.
    # We'll just take the first 100 matches across the codebase.
    match_limit = 100
    match_count = 0
    
    try:
        for root, dirs, files in os.walk(directory):
            # Modify dirs in-place to prune ignored directories
            dirs[:] = [d for d in dirs if d not in ignored_dirs]
            
            for file in files:
                # Check extension early to avoid reading binaries
                ext = os.path.splitext(file)[1].lower()
                if ext in ignored_extensions:
                    continue
                    
                filepath = os.path.join(root, file)
                
                try:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        for line_num, line in enumerate(f, 1):
                            if query in line:
                                formatted_match = f"{os.path.relpath(filepath, start='.')}:{line_num}: {line.strip()}"
                                results.append(formatted_match)
                                match_count += 1
                                
                                if match_count >= match_limit:
                                     results.append(f"\n... [Truncated: Reached match limit of {match_limit}] ...")
                                     return "\n".join(results)
                                     
                        # Extra safeguard: limit matches per file to 5
                        file_matches = [r for r in results if r.startswith(os.path.relpath(filepath, start='.'))]
                        if len(file_matches) > 5:
                            # Keep only the first 5 for this file
                            results = [r for r in results if not r.startswith(os.path.relpath(filepath, start='.'))] + file_matches[:5]
                            results.append(f"{os.path.relpath(filepath, start='.')}: ... [Truncated: More matches in this file]")
                except Exception as file_e:
                    # We ignore individual file read errors (e.g. permission denied) to keep searching
                    pass
                    
        if not results:
            return f"No matches found for '{query}' in '{directory}'."
            
        return "\n".join(results)
        
    except Exception as e:
        return f"Error executing search: {e}"

@tool
def read_file(filepath: str) -> str:
    """
    Reads and returns the complete text content of a specified file.
    Use this immediately after finding a relevant file using search_codebase, 
    so you can see the full context and surrounding code.
    
    Args:
        filepath: The relative or absolute path to the file you want to read.
        
    Returns:
        The content of the file, or a clear error message if the file cannot be accessed.
    """
    if not os.path.exists(filepath):
        return f"Error: The file '{filepath}' does not exist. Please double-check the path."
        
    if not os.path.isfile(filepath):
        return f"Error: The path '{filepath}' is a directory, not a file. Use search_codebase instead to look inside directories."
        
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            
            # Context compression: remove excessive blank lines
            lines = content.split('\n')
            compact_lines = [line for line in lines if line.strip() != ""]
            compact_content = '\n'.join(compact_lines)
            
            # Hard truncation at 10000 characters
            if len(compact_content) > 10000:
                compact_content = compact_content[:10000]
                compact_content += "\n\n[TRUNCATED: File exceeds maximum context length. Use targeted search instead.]"
                return compact_content
                
            return compact_content
    except UnicodeDecodeError:
        return f"Error: File '{filepath}' appears to be a binary file or uses an unsupported encoding. Cannot read as text."
    except Exception as e:
        return f"Error reading file '{filepath}': {e}"

@tool
def edit_code(filepath: str, old_snippet: str, new_snippet: str) -> str:
    """
    Edits a specific file by replacing a block of existing code with a new block of code.
    You MUST provide the exact `old_snippet` as it currently exists in the file, including all whitespace, indentation, and newlines.
    If the old_snippet appears multiple times, ALL occurrences will be replaced.
    
    Args:
        filepath: The path to the file you want to edit.
        old_snippet: The exact string of code currently in the file that you want to replace.
        new_snippet: The new string of code you want to insert in its place.
        
    Returns:
        A success message indicating the file was saved, or a detailed error if the edit failed (e.g. if the old_snippet was not found).
    """
    if not os.path.exists(filepath):
        return f"Error: The file '{filepath}' does not exist. Cannot edit."
        
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            
        if old_snippet not in content:
            # Provide a helpful error message to guide the LLM
            return (
                f"Error: Could not find the exact `old_snippet` within '{filepath}'. "
                "Ensure you have included the correct whitespace and indentation. "
                "Use the `read_file` tool to double-check the exact formatting of the code you want to replace."
            )
            
        # Count occurrences and replace ALL of them
        occurrences = content.count(old_snippet)
        new_content = content.replace(old_snippet, new_snippet)
        
        with open(filepath, 'w', encoding='utf-8', newline='') as f:
            f.write(new_content)
            
        if occurrences > 1:
            return f"Success! Replaced {occurrences} occurrences of the snippet and saved '{filepath}'."
        return f"Success! Successfully replaced the snippet and saved '{filepath}'."
        
    except Exception as e:
        return f"Error attempting to edit file '{filepath}': {e}"

