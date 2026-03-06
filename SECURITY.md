# Security Policy

## Supported Versions

Currently, only the latest `main` branch version of Omni-Maintainer is supported with security updates.

| Version | Supported          |
| ------- | ------------------ |
| v1.0.x  | :white_check_mark: |
| < 1.0   | :x:                |

## Reporting a Vulnerability

If you discover a security vulnerability within Omni-Maintainer, please DO NOT open a public issue.

Instead, please send an email to the founder of Omni-IDE. Security vulnerabilities will be addressed promptly.

### Scope of Security
Omni-Maintainer operates autonomously and interacts with GitHub APIs and LLM APIs. 
- Please ensure your `.env` file containing the `GITHUB_ACCESS_TOKEN` and `GEMINI_API_KEY` is completely excluded from your version control (added to `.gitignore`).
- The agent executes tools locally on your machine. We strongly recommend running the agent in a containerized or sandboxed environment (like Docker) if it is being used to evaluate untrusted codebases or issues.
- The `publish_pull_request` script sanitizes output to redact your GitHub tokens before printing to the terminal, but please be cautious when sharing logs.
