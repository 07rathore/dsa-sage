import re

import requests

GRAPHQL_URL = "https://leetcode.com/graphql"
HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com",
}


def _strip_html(html: str) -> str:
    if not html:
        return ""
    text = re.sub(r"<[^>]+>", "", html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def get_problems_by_topic(topic_slug: str, difficulty: str, limit: int = 10) -> list[dict]:
    query = """
    query problemsetQuestionList($categorySlug: String, $limit: Int, $skip: Int, $filters: QuestionListFilterInput) {
      problemsetQuestionList: questionList(categorySlug: $categorySlug limit: $limit skip: $skip filters: $filters) {
        total: totalNum
        questions: data {
          difficulty
          frontendQuestionId: questionFrontendId
          paidOnly: isPaidOnly
          title
          titleSlug
          topicTags { name slug }
          acRate
        }
      }
    }
    """
    variables = {
        "categorySlug": "",
        "limit": limit,
        "skip": 0,
        "filters": {
            "tags": [topic_slug],
            "difficulty": difficulty.upper(),
        },
    }

    response = requests.post(
        GRAPHQL_URL,
        json={"query": query, "variables": variables},
        headers=HEADERS,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    questions = (
        data.get("data", {})
        .get("problemsetQuestionList", {})
        .get("questions", [])
    )

    problems = []
    for q in questions:
        if q.get("paidOnly"):
            continue
        problems.append(
            {
                "id": q.get("frontendQuestionId"),
                "title": q.get("title"),
                "titleSlug": q.get("titleSlug"),
                "difficulty": q.get("difficulty"),
                "acRate": q.get("acRate"),
                "url": f"https://leetcode.com/problems/{q.get('titleSlug')}",
            }
        )
    return problems


def get_problem_detail(title_slug: str) -> dict:
    query = """
    query questionData($titleSlug: String!) {
      question(titleSlug: $titleSlug) {
        questionId
        title
        content
        difficulty
        topicTags { name }
        hints
        exampleTestcases
      }
    }
    """
    variables = {"titleSlug": title_slug}

    response = requests.post(
        GRAPHQL_URL,
        json={"query": query, "variables": variables},
        headers=HEADERS,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    question = data.get("data", {}).get("question")
    if not question:
        return {}

    return {
        "questionId": question.get("questionId"),
        "title": question.get("title"),
        "content": _strip_html(question.get("content", "")),
        "difficulty": question.get("difficulty"),
        "topicTags": [tag.get("name") for tag in question.get("topicTags", [])],
        "hints": question.get("hints", []),
        "exampleTestcases": question.get("exampleTestcases"),
    }
