# BriefReady AI

**BriefReady AI** is an AI-powered project brief review tool that converts unclear client requests into structured, reviewable project briefs.

It helps separate confirmed requirements from unclear statements and missing decisions, reducing misunderstandings between clients and developers.

## Features

- **AI Brief Generation:** Converts client requests into structured project briefs.
- **Requirement Verification:** Checks whether confirmed requirements are supported by the client's original words.
- **Unclear and Missing Items:** Identifies statements and decisions that need clarification.
- **Client Questions:** Generates questions to help clarify project requirements.
- **Deliverables Checklist:** Allows users to track project deliverables.
- **Project Intelligence:** Displays project complexity, estimated effort and risks.
- **Project Templates:** Includes Website, Mobile App, E-commerce and Marketing presets.
- **PDF Export:** Downloads the project brief as a PDF report.
- **Markdown Export:** Downloads the brief in Markdown format.
- **Client Sign-off:** Records client approval or change requests.
- **Saved History:** Stores previously generated project briefs.
- **Brief Comparison:** Compares two saved briefs using their scores and requirement counts.
- **AI Fallback:** Uses rule-based fallback when the AI service is unavailable.

## Technology Stack

- Python
- Flask
- HTML, CSS and JavaScript
- Google Gemini API
- SQLite
- ReportLab

## Run Locally

### 1. Clone the repository

```bash
git clone https://github.com/anitha2012007-hash/briefready.git
cd briefready
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

Add your Gemini API key and other required configuration values.

Never commit your actual API key or `.env` file to GitHub.

### 5. Run the application

```bash
python app.py
```

Open:

http://127.0.0.1:5000

## How It Works

1. The user enters a project request or selects a project template.
2. The Flask application sends the request for analysis.
3. The AI analyzer generates and verifies the structured brief.
4. The application displays confirmed requirements, unclear items, missing decisions and client questions.
5. The user can edit the brief and track deliverables.
6. The brief can be exported as PDF or Markdown.
7. Client approval or change requests can be recorded.
8. Saved briefs can be viewed and compared through the history section.

## Deployment

The application is deployed using Render.

**Live Application:** https://briefready-ivms.onrender.com

**GitHub Repository:** https://github.com/anitha2012007-hash/briefready

## Testing

The following local checks have been completed:

- Empty input validation.
- Short input validation.
- Saved brief history.
- Analysis page refresh.
- Checklist updates and persistence.
- PDF and Markdown exports.
- Client approval and change-request recording.
- Project template selection.
- Brief comparison.

**Known limitation:** Gemini availability depends on API quota and service availability. AI analysis may temporarily fail when the provider is overloaded or the quota is reached.

## Future Improvements

- More project templates.
- More detailed version-to-version comparisons.
- Secure user authentication and access-controlled client approvals.
- Persistent cloud database storage.
- Improved AI availability and reliability.