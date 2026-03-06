import subprocess
import os
import requests

from smolagents import tool

@tool
def get_git_diff(directory: str = "workspace_repo") -> str:
    """
    Returns the current git diff of the repository.
    Use this to review the changes you just made to the codebase before committing them.
    
    Args:
        directory: The path to the git repository. Defaults to "workspace_repo".
        
    Returns:
        The text output of the `git diff` command, or an error message.
    """
    try:
        if not os.path.exists(directory):
            return f"Error: Directory '{directory}' does not exist."
            
        result = subprocess.run(
            ["git", "diff"],
            cwd=directory,
            capture_output=True,
            text=True,
            check=True
        )
        if not result.stdout:
            
            # If no unstaged changes, check if there are staged changes
            staged_result = subprocess.run(
                ["git", "diff", "--cached"],
                cwd=directory,
                capture_output=True,
                text=True,
                check=True
            )
            if staged_result.stdout:
                return f"Staged changes:\n{staged_result.stdout}"
            
            # Check untracked files
            status_result = subprocess.run(
                ["git", "status", "-s"],
                cwd=directory,
                capture_output=True,
                text=True,
                check=True
            )
            if status_result.stdout:
                 return f"There are untracked/modified files but they are not in the standard git diff output. git status:\n{status_result.stdout}"
                 
            return "No local changes found. Working tree is clean."
            
        return result.stdout
    except subprocess.CalledProcessError as e:
        return f"Error executing git diff: {e.stderr}"
    except Exception as e:
        return f"An unexpected error occurred: {str(e)}"

@tool
def create_branch(branch_name: str, directory: str = "workspace_repo") -> str:
    """
    Creates a new branch or switches to it if it already exists.
    
    Args:
        branch_name: The name of the branch to create/checkout.
        directory: The path to the git repository. Defaults to "workspace_repo".
        
    Returns:
        A success message or an error description.
    """
    if not os.path.exists(directory):
            return f"Error: Directory '{directory}' does not exist."
            
    try:
        # Check if branch exists
        branch_check = subprocess.run(
            ["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch_name}"],
            cwd=directory
        )
        
        if branch_check.returncode == 0:
            # Branch exists, check it out
            result = subprocess.run(
                ["git", "checkout", branch_name],
                cwd=directory,
                capture_output=True,
                text=True,
                check=True
            )
            return f"Branch '{branch_name}' already exists. Switched to it successfully.\n{result.stdout}"
        else:
            # Branch does not exist, create and checkout
            result = subprocess.run(
                ["git", "checkout", "-b", branch_name],
                cwd=directory,
                capture_output=True,
                text=True,
                check=True
            )
            return f"Created and switched to new branch '{branch_name}'.\n{result.stdout}"
            
    except subprocess.CalledProcessError as e:
        return f"Error executing git branch operation: {e.stderr}"
    except Exception as e:
        return f"An unexpected error occurred: {str(e)}"

@tool
def publish_pull_request(commit_message: str, pr_title: str, pr_body: str, directory: str = "workspace_repo") -> str:
    """
    Adds all changed files, commits them, pushes to the remote repository, and opens a Pull Request on GitHub.
    Call this tool when you have finished editing the code to submit your work in one step.
    
    Args:
        commit_message: The semantic commit message (e.g., 'fix(auth): add password null check').
        pr_title: The title of the pull request.
        pr_body: The description/body of the pull request.
        directory: The path to the git repository. Defaults to "workspace_repo".
        
    Returns:
        A success message with the PR URL, or an error description.
    """
    if not os.path.exists(directory):
            return f"Error: Directory '{directory}' does not exist."
            
    token = os.environ.get("GITHUB_ACCESS_TOKEN")
    owner = os.environ.get("GITHUB_OWNER")
    repo = os.environ.get("GITHUB_REPO")
    
    if not token or not owner or not repo:
        return "Error: GITHUB_ACCESS_TOKEN, GITHUB_OWNER, and GITHUB_REPO must be set in environment."
            
    try:
        # 1. Add all changes
        subprocess.run(
            ["git", "add", "."],
            cwd=directory,
            capture_output=True,
            text=True,
            check=True
        )
        
        # 2. Commit
        commit_result = subprocess.run(
            ["git", "commit", "-m", commit_message],
            cwd=directory,
            capture_output=True,
            text=True
        )
        
        if commit_result.returncode != 0:
            if "nothing to commit" in commit_result.stdout or "nothing to commit" in commit_result.stderr:
                 return "Error: Nothing to commit. Did you actually make changes using edit_code?"
            return f"Error executing git commit: {commit_result.stderr or commit_result.stdout}"
            
        # 3. Get current branch
        branch_result = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=directory,
            capture_output=True,
            text=True,
            check=True
        )
        branch_name = branch_result.stdout.strip()
        
        # 4. Push to remote
        remote_url = f"https://{token}@github.com/{owner}/{repo}.git"
        push_result = subprocess.run(
            ["git", "push", "--set-upstream", remote_url, branch_name],
            cwd=directory,
            capture_output=True,
            text=True
        )
             
        if push_result.returncode != 0:
            error_msg = push_result.stderr.replace(token, "[REDACTED]")
            return f"Success committing, but Error pushing to remote: {error_msg}"
            
        # 5. Create PR via GitHub API
        url = f"https://api.github.com/repos/{owner}/{repo}/pulls"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        data = {
            "title": pr_title,
            "body": pr_body,
            "head": branch_name,
            "base": "main"
        }
        
        response = requests.post(url, headers=headers, json=data)
        
        if response.status_code == 201:
            pr_data = response.json()
            return f"SUCCESS: Pull Request opened successfully! URL: {pr_data.get('html_url')}"
        elif response.status_code == 422:
            return "SUCCESS: Pull request already exists for this branch. Moving on."
        else:
            return f"Error creating Pull Request: HTTP {response.status_code} - {response.text}"
            
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr.replace(token, "[REDACTED]") if e.stderr and token else str(e)
        return f"Error executing git command: {error_msg}"
    except Exception as e:
        error_msg = str(e).replace(token, "[REDACTED]") if token else str(e)
        return f"An unexpected error occurred: {error_msg}"
