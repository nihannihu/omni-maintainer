import os
import requests
from smolagents import tool

@tool
def get_github_issue(issue_number: int) -> str:
    """
    Fetches the details of a specific GitHub issue from the repository.
    This tool allows you to read user bug reports and feature requests.
    
    Args:
        issue_number: The integer ID of the issue to fetch (e.g., 3 for Issue #3).

    Returns:
        A string containing the issue title and body, or an error message if the fetch failed.
    """
    token = os.environ.get("GITHUB_ACCESS_TOKEN")
    owner = os.environ.get("GITHUB_OWNER")
    repo = os.environ.get("GITHUB_REPO")

    if not all([token, owner, repo]):
        return "Error: Missing required environment variables: GITHUB_ACCESS_TOKEN, GITHUB_OWNER, GITHUB_REPO."

    url = f"https://api.github.com/repos/{owner}/{repo}/issues/{issue_number}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 404:
            return f"Error: Issue #{issue_number} not found."
            
        response.raise_for_status()
        issue = response.json()
        
        # Format the output into a clean string for the LLM
        title = issue.get("title", "No Title")
        body = issue.get("body", "No Body")
        
        return f"Issue #{issue_number}: {title}\n\nDescription:\n{body}"

    except requests.exceptions.RequestException as e:
        return f"Error fetching issue #{issue_number} from GitHub API: {e}"
    except Exception as e:
        return f"An unexpected error occurred: {e}"

# We modify the original function slightly so we don't break Sprint 1.1 test, 
# but our primary focus is the tool above.
def fetch_latest_open_issue():
    """
    Fetches the most recent open issue from the specified GitHub repository.
    Returns a dictionary containing the Title, Body, and Issue Number, or None if an error occurs.
    """
    token = os.environ.get("GITHUB_ACCESS_TOKEN")
    owner = os.environ.get("GITHUB_OWNER")
    repo = os.environ.get("GITHUB_REPO")

    if not all([token, owner, repo]):
        print("Error: Missing required environment variables (GITHUB_ACCESS_TOKEN, GITHUB_OWNER, GITHUB_REPO).")
        return None

    url = f"https://api.github.com/repos/{owner}/{repo}/issues"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github.v3+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }
    
    params = {
        "state": "open",
        "sort": "created",
        "direction": "desc",
        "per_page": 10
    }

    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        
        issues = response.json()
        
        if not issues:
            print("No open issues found in the repository.")
            return None
            
        issue = None
        for item in issues:
            if "pull_request" not in item:
                issue = item
                break
        
        if not issue:
             issue = issues[0]
             
        return {
            "title": issue.get("title"),
            "body": issue.get("body"),
            "number": issue.get("number")
        }

    except requests.exceptions.RequestException as e:
        print(f"Error fetching issue from GitHub API: {e}")
        return None

if __name__ == "__main__":
    issue_data = fetch_latest_open_issue()
    if issue_data:
         print(f"Issue #{issue_data['number']}: {issue_data['title']}")
