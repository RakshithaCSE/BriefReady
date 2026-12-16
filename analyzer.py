
"""Gemini-powered brief analysis with retry and error handling."""

import json
import os
import re
import time

from google import genai
from google.genai import types


class AnalysisError(Exception):
    """Raised with a user-readable message when analysis fails."""

    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.status_code = status_code


SCHEMA_HINT = """{
  "project_title": "short title for the project",
  "summary": "2-3 sentence plain-language summary",
  "clarity_score": 0-100,
  "confirmed": [{"requirement": "...", "evidence": "..."}],
  "unclear": [{"statement": "...", "why_unclear": "...", "clarification": "..."}],
  "missing": [{"decision": "...", "category": "Budget|Timeline|Users|Technology|Design|Payments|Security|Integrations|Scope|Hosting|Other", "why_it_matters": "...", "priority": "High|Medium|Low"}],
  "questions": [{"question": "...", "category": "...", "why": "..."}],
  "deliverables": [{"task": "...", "phase": "Discovery|Design|Development|Testing|Launch"}],
  "assumptions": ["..."],
  "intelligence": {
    "complexity": "Low|Medium|High|Very High",
    "complexity_score": 1-10,
    "estimated_effort": "...",
    "risks": [{"risk": "...", "severity": "High|Medium|Low", "mitigation": "..."}],
    "observations": ["..."]
  }
}"""


SYSTEM_PROMPT = f"""You are a senior software consultant who reviews client project briefs for developers.

Separate clearly stated requirements from vague or missing information.

Rules:
- Confirmed requirements must actually appear in the request. Evidence must be copied from the request.
- Never invent confirmed requirements.
-- Never repeat a confirmed requirement in the unclear or missing sections.
- Confirmed describes what the client explicitly requested.
- Unclear describes only additional details that are genuinely ambiguous.
- Example: If "Customers should order food" is confirmed, unclear may mention
  "The client has not specified how customers browse menus or complete checkout."
- Do not copy the confirmed requirement as the unclear statement.
- Do not repeat the same concept across unclear, missing and questions.
- Identify relevant missing decisions.
- Priority definitions: High = blocks the estimate or architecture. Medium = changes scope. Low = can be decided later.
- Check relevant domain requirements:
  * Portfolio sites: CMS, SEO, analytics, image protection, social links.
  * Marketplaces and delivery: payouts, dispatch, tracking, notifications, refunds, cancellations, reviews, admin tools.
  * Booking and membership apps: cancellations, waitlists, payments, integrations, privacy, admin tools.
  * Apps with accounts: authentication and data privacy.
- Write 6-10 specific client questions.
- Write 8-14 deliverables across project phases.
- Do not assume answers to unresolved decisions.
- In estimated_effort, state a range and its assumptions.
- Make every analysis specific to the request.
- If the input is not a project request, return clarity_score 0 and ask the client to describe their project.
- Return ONLY valid JSON without Markdown.

{SCHEMA_HINT}"""


PHASES = ("Discovery", "Design", "Development", "Testing", "Launch")
PRIORITIES = ("High", "Medium", "Low")

_client = None
_client_key = None


def _get_client():
    """Create or reuse the Gemini client for the configured API key."""
    global _client, _client_key

    key = os.getenv("GEMINI_API_KEY")

    if not key:
        raise AnalysisError(
            "Gemini API key is missing. Add GEMINI_API_KEY to your .env file.",
            503,
        )

    if _client is None or _client_key != key:
        try:
            _client = genai.Client(
                api_key=key,
                http_options=types.HttpOptions(
                    timeout=30000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
            _client_key = key
        except Exception as exc:
            raise AnalysisError(
                "Could not connect to Gemini. Check your API configuration.",
                503,
            ) from exc

    return _client


def _get_models():
    """Get configured Gemini models in fallback order."""
    configured = os.getenv("GEMINI_MODELS", "").strip()

    if configured:
        models = [
            model.strip()
            for model in configured.split(",")
            if model.strip()
        ]
    else:
        models = [
            os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            os.getenv("GEMINI_FALLBACK_MODEL", "gemini-flash-latest"),
        ]

    # Remove duplicates while preserving order.
    return list(dict.fromkeys(models))


def _extract_json(response_text):
    """Extract JSON from Gemini's response."""
    if not response_text:
        raise ValueError("Empty Gemini response.")

    text = response_text.strip()

    # Remove Markdown code fences if present.
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")

        if start == -1 or end == -1 or end <= start:
            raise

        return json.loads(text[start:end + 1])


def _list(value):
    return value if isinstance(value, list) else []


def _str(value, default=""):
    if value is None:
        return default
    return str(value).strip()


def _int(value, default=0, minimum=0, maximum=100):
    try:
        return max(minimum, min(int(value), maximum))
    except (ValueError, TypeError):
        return default


def _norm_text(value):
    return re.sub(r"\s+", " ", _str(value)).strip().lower()


def dedupe(items, key):
    """Remove duplicate dictionary entries."""
    output = []
    seen = set()

    for item in items:
        if not isinstance(item, dict):
            continue

        value = _norm_text(item.get(key))

        if value and value not in seen:
            seen.add(value)
            output.append(item)

    return output


def clarity_score(result):
    """Normalize the clarity score."""
    return _int(result.get("clarity_score"), 0, 0, 100)


def normalize(result):
    """Validate and normalize the Gemini result."""
    if not isinstance(result, dict):
        raise ValueError("Gemini did not return a JSON object.")

    intelligence = result.get("intelligence")

    if not isinstance(intelligence, dict):
        intelligence = {}

    confirmed = [
        item for item in _list(result.get("confirmed"))
        if isinstance(item, dict)
    ]

    unclear = [
        item for item in _list(result.get("unclear"))
        if isinstance(item, dict)
    ]

    missing = [
        item for item in _list(result.get("missing"))
        if isinstance(item, dict)
    ]

    questions = [
        item for item in _list(result.get("questions"))
        if isinstance(item, dict)
    ]

    deliverables = [
        item for item in _list(result.get("deliverables"))
        if isinstance(item, dict)
    ]

    risks = [
        item for item in _list(intelligence.get("risks"))
        if isinstance(item, dict)
    ]

    normalized = {
        "project_title": _str(result.get("project_title"), "Untitled Project"),
        "summary": _str(result.get("summary")),
        "clarity_score": clarity_score(result),
        "confirmed": dedupe(confirmed, "requirement"),
        "unclear": dedupe(unclear, "statement"),
        "missing": dedupe(missing, "decision"),
        "questions": dedupe(questions, "question"),
        "deliverables": dedupe(deliverables, "task"),
        "assumptions": [
            _str(item) for item in _list(result.get("assumptions"))
            if _str(item)
        ],
        "intelligence": {
            "complexity": _str(intelligence.get("complexity"), "Medium"),
            "complexity_score": _int(
                intelligence.get("complexity_score"), 5, 1, 10
            ),
            "estimated_effort": _str(
                intelligence.get("estimated_effort"),
                "Estimate requires further discussion."
            ),
            "risks": risks,
            "observations": [
                _str(item)
                for item in _list(intelligence.get("observations"))
                if _str(item)
            ],
        },
    }

    if not normalized["project_title"]:
        raise ValueError("Gemini did not return a project title.")

    return normalized


def analyze_brief(request_text):
    """Analyze a project brief using Gemini with model fallback."""

    if not isinstance(request_text, str) or not request_text.strip():
        raise AnalysisError("Please enter a project description.", 400)

    client = _get_client()
    models = _get_models()

    if not models:
        raise AnalysisError(
            "No Gemini models are configured. Check your .env file.",
            503,
        )

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        temperature=0.4,
    )

    last_error = None
    overloaded_count = 0

    print(f"[BriefReady] Models to try: {', '.join(models)}")

    for model in models:
        print(f"[BriefReady] Trying Gemini model: {model}")

        # Retry temporary 503 errors once.
        for attempt in range(2):
            started = time.time()

            try:
                response = client.models.generate_content(
                    model=model,
                    contents=(
                        "CLIENT PROJECT REQUEST:\n"
                        f'"""\n{request_text}\n"""'
                    ),
                    config=config,
                )

                response_text = getattr(response, "text", None)

                if not response_text:
                    raise ValueError("Gemini returned an empty response.")

                result = _extract_json(response_text)
                normalized = normalize(result)

                print(
                    f"[BriefReady] Analysis successful using {model} "
                    f"in {time.time() - started:.1f}s"
                )

                return normalized

            except json.JSONDecodeError as exc:
                last_error = exc
                print(f"[BriefReady] Invalid JSON from {model}: {exc}")
                break

            except Exception as exc:
                last_error = exc
                error_info = str(exc).lower()

                print(
                    f"[BriefReady] Gemini error ({model}) after "
                    f"{time.time() - started:.1f}s: "
                    f"{type(exc).__name__}: {str(exc)[:300]}"
                )

                if any(term in error_info for term in (
                    "api key", "401", "403",
                    "unauthenticated", "permission denied"
                )):
                    raise AnalysisError(
                        "Gemini authentication failed. Check your API key and permissions.",
                        503,
                    ) from exc

                if "404" in error_info or "not_found" in error_info:
                    print(f"[BriefReady] Model unavailable: {model}")
                    break

                if any(term in error_info for term in (
                    "429", "resource_exhausted", "quota"
                )):
                    overloaded_count += 1
                    print(
                        f"[BriefReady] API quota/rate limit reached for {model}."
                    )
                    break

                if any(term in error_info for term in (
                    "deadline", "timed out", "timeout", "504"
                )):
                    print(
                        f"[BriefReady] {model} timed out; switching model."
                    )
                    break

                if any(term in error_info for term in (
                    "503", "unavailable", "high demand",
                    "500", "502", "servererror",
                    "service unavailable", "connection reset"
                )):
                    overloaded_count += 1

                    if attempt == 0:
                        print(
                            f"[BriefReady] {model} temporarily unavailable. "
                            "Waiting 3 seconds before one retry."
                        )
                        time.sleep(3)
                        continue

                    print(
                        f"[BriefReady] {model} is still unavailable; "
                        "switching model."
                    )
                    break

                raise AnalysisError(
                    "Unable to analyze your project. Please try again later.",
                    502,
                ) from exc

    if overloaded_count:
        raise AnalysisError(
            "Gemini is currently busy or your API quota/rate limit "
            "has been reached. Please try again later and check "
            "your Google AI Studio usage limits.",
            503,
        ) from last_error

    raise AnalysisError(
        "All available Gemini models failed to analyze your project. "
        "Please try again later.",
        503,
    ) from last_error
