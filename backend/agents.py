import json
import os
import re
import time

import openai

DEFAULT_MODELS = [
    "gpt-4o-mini",
]

MAX_RETRIES = 3


def _get_models() -> list[str]:
    preferred = os.environ.get("GITHUB_MODEL")
    models = ([preferred] if preferred else []) + DEFAULT_MODELS
    seen = set()
    result = []
    for model in models:
        if model not in seen:
            seen.add(model)
            result.append(model)
    return result


def _get_client() -> openai.OpenAI:
    api_key = os.environ.get("GITHUB_TOKEN")
    if not api_key:
        raise ValueError("GITHUB_TOKEN environment variable is not set")

    base_url = os.environ.get(
        "GITHUB_API_BASE_URL",
        "https://models.inference.ai.azure.com",
    )

    return openai.OpenAI(
        base_url=base_url,
        api_key=api_key,
    )


def _parse_json_response(text: str) -> dict:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise


def _is_rate_limit_error(error: Exception | str) -> bool:
    msg = str(error).lower()
    return any(
        token in msg
        for token in ("429", "quota", "rate limit", "resourceexhausted", "limit: 0")
    )


def _extract_retry_delay(error: Exception | str) -> float:
    msg = str(error)
    for pattern in (
        r"retry in ([\d.]+)s",
        r"retry_delay.*?seconds:\s*(\d+)",
        r'"seconds":\s*(\d+)',
    ):
        match = re.search(pattern, msg, re.IGNORECASE | re.DOTALL)
        if match:
            return float(match.group(1)) + 1
    return 5.0


def _local_difficulty(user_history: list) -> dict:
    solved_count = len(user_history)
    scores = [h.get("score", 0) for h in user_history if h.get("score") is not None]
    avg_score = sum(scores) / len(scores) if scores else 0

    if solved_count < 3 or avg_score < 60:
        return {
            "difficulty": "EASY",
            "reason": "Fewer than 3 solved or average score below 60 (offline fallback)",
        }
    if solved_count >= 7 and avg_score > 80:
        return {
            "difficulty": "HARD",
            "reason": "7+ solved with average score above 80 (offline fallback)",
        }
    return {
        "difficulty": "MEDIUM",
        "reason": "Steady progress — stepping up difficulty (offline fallback)",
    }


def _call_agent(prompt: str) -> dict:
    try:
        client = _get_client()
        last_error = None

        for model_name in _get_models():
            for attempt in range(MAX_RETRIES):
                try:
                    response = client.chat.completions.create(
                        model=model_name,
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=1200,
                    )
                    content = (
                        response.choices[0].message.content
                        if response.choices
                        else None
                    )
                    if not content:
                        raise ValueError("No response content received from model")
                    return _parse_json_response(content)
                except Exception as e:
                    last_error = e
                    if _is_rate_limit_error(e) and attempt < MAX_RETRIES - 1:
                        time.sleep(_extract_retry_delay(e))
                        continue
                    break

        return {"error": str(last_error)}
    except Exception as e:
        return {"error": str(e)}


def get_next_problem(topic: str, user_history: list) -> dict:
    prompt = f"""Given topic "{topic}" and user history {json.dumps(user_history)} (list of solved problem ids and scores),
decide the appropriate difficulty: EASY if fewer than 3 solved or avg score < 60,
MEDIUM if 3-7 solved and avg score 60-80, HARD if 7+ solved and avg score > 80.
Return only valid JSON with no markdown formatting:
{{ "difficulty": "EASY/MEDIUM/HARD", "reason": "why this difficulty" }}"""

    result = _call_agent(prompt)
    if "error" in result and _is_rate_limit_error(result["error"]):
        return _local_difficulty(user_history)
    return result


def analyze_solution(problem_title: str, problem_description: str, user_code: str) -> dict:
    prompt = f"""You are an expert DSA coach analyzing a student's solution.
Problem: {problem_title}
Description: {problem_description}
Student's code: {user_code}

Analyze and return only valid JSON with no markdown formatting:
{{
  "correctness": {{ "score": 0-100, "verdict": "Correct/Partially Correct/Incorrect", "issues": [] }},
  "time_complexity": {{ "given": "O(?)", "optimal": "O(?)", "score": 0-100, "improvement": "How the time complexity can be improved" }},
  "space_complexity": {{ "given": "O(?)", "optimal": "O(?)", "score": 0-100, "improvement": "How the space complexity can be improved" }},
  "code_quality": {{ "score": 0-100, "issues": [] }},
  "best_solution": {{ "approach": "High level description of the best solution", "why": "Why this approach is better", "key_points": [] }},
  "overall_score": 0-100,
  "dry_run": "Step by step trace of what the code actually does on example input",
  "summary": "2 sentence verdict"
}}"""
    return _call_agent(prompt)


def get_hint(
    problem_title: str,
    problem_description: str,
    user_code: str,
    hint_level: int,
) -> dict:
    prompt = f"""You are a DSA tutor. Give a level {hint_level} hint for this problem.
hint_level 1: Just a nudge, no approach revealed (1-2 sentences)
hint_level 2: Suggest the right approach/pattern (2-3 sentences)
hint_level 3: Step by step logic breakdown, no actual code

Problem: {problem_title}: {problem_description}
Student's current code: {user_code}
Return only valid JSON with no markdown formatting:
{{ "hint": "hint text", "pattern_hint": "name of pattern if level 2 or 3, else null" }}"""
    return _call_agent(prompt)


def get_pattern_insight(problem_title: str, user_code: str, topic: str) -> dict:
    prompt = f"""After a problem is solved, identify the pattern used.
Problem: {problem_title}
Student's solution: {user_code}
Topic: {topic}

Return only valid JSON with no markdown formatting:
{{
  "pattern_name": "e.g. Sliding Window, Two Pointers, Binary Search",
  "pattern_explanation": "How this pattern works in 2-3 sentences",
  "pattern_tip": "Key thing to remember about this pattern",
  "similar_problems": ["problem name 1", "problem name 2", "problem name 3"]
}}"""
    return _call_agent(prompt)


def get_weekly_plan(user_history: list, weak_topics: list) -> dict:
    prompt = f"""Given user history {json.dumps(user_history)} and weak topics {json.dumps(weak_topics)}, generate a 7-day plan.
Return only valid JSON with no markdown formatting:
{{
  "week_goal": "One sentence goal",
  "days": [
    {{ "day": 1, "topic": "topic name", "focus": "what to focus on", "problem_count": 2 }},
    ... 7 days total
  ],
  "encouragement": "Personalized motivational line"
}}"""
    return _call_agent(prompt)
