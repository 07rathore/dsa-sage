import os

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

import agents
import leetcode_api

load_dotenv()

app = Flask(__name__)
CORS(app)

TOPIC_ROADMAP = {
    "tiers": [
        {
            "tier": 1,
            "name": "Foundations",
            "topics": [
                {
                    "name": "Arrays & Strings",
                    "slug": "array",
                    "description": "Master indexing, traversal, and in-place manipulation of arrays and strings.",
                    "prerequisite": None,
                },
                {
                    "name": "Basic Math & Patterns",
                    "slug": "math",
                    "description": "Build number theory intuition, modular arithmetic, and pattern recognition skills.",
                    "prerequisite": None,
                },
            ],
        },
        {
            "tier": 2,
            "name": "Core Patterns",
            "topics": [
                {
                    "name": "Two Pointers",
                    "slug": "two-pointers",
                    "description": "Solve sorted array and string problems by moving pointers from both ends or at different speeds.",
                    "prerequisite": "array",
                },
                {
                    "name": "Sliding Window",
                    "slug": "sliding-window",
                    "description": "Efficiently process contiguous subarrays and substrings with expanding and shrinking windows.",
                    "prerequisite": "two-pointers",
                },
                {
                    "name": "Binary Search",
                    "slug": "binary-search",
                    "description": "Apply divide-and-conquer search on sorted data and monotonic answer spaces.",
                    "prerequisite": "array",
                },
                {
                    "name": "Hashing",
                    "slug": "hash-table",
                    "description": "Use hash maps and sets for O(1) lookups, frequency counting, and deduplication.",
                    "prerequisite": "array",
                },
            ],
        },
        {
            "tier": 3,
            "name": "Data Structures",
            "topics": [
                {
                    "name": "Linked List",
                    "slug": "linked-list",
                    "description": "Manipulate singly and doubly linked lists with pointer rewiring and cycle detection.",
                    "prerequisite": "array",
                },
                {
                    "name": "Stack & Queue",
                    "slug": "stack",
                    "description": "Apply LIFO and FIFO structures for parsing, monotonic stacks, and BFS foundations.",
                    "prerequisite": "array",
                },
                {
                    "name": "Recursion",
                    "slug": "recursion",
                    "description": "Break problems into subproblems with base cases, call stacks, and backtracking.",
                    "prerequisite": "array",
                },
            ],
        },
        {
            "tier": 4,
            "name": "Trees",
            "topics": [
                {
                    "name": "Binary Trees",
                    "slug": "tree",
                    "description": "Traverse and manipulate binary trees with DFS, BFS, and recursive decomposition.",
                    "prerequisite": "linked-list",
                },
                {
                    "name": "BST",
                    "slug": "binary-search-tree",
                    "description": "Leverage ordering properties of binary search trees for efficient search and validation.",
                    "prerequisite": "tree",
                },
                {
                    "name": "Heaps",
                    "slug": "heap-priority-queue",
                    "description": "Use priority queues for top-K problems, merging streams, and scheduling tasks.",
                    "prerequisite": "tree",
                },
            ],
        },
        {
            "tier": 5,
            "name": "Advanced",
            "topics": [
                {
                    "name": "Graphs BFS/DFS",
                    "slug": "graph",
                    "description": "Explore connected components, shortest paths, and topological ordering on graphs.",
                    "prerequisite": "tree",
                },
                {
                    "name": "Dynamic Programming",
                    "slug": "dynamic-programming",
                    "description": "Build optimal solutions by combining overlapping subproblems with memoization or tabulation.",
                    "prerequisite": "recursion",
                },
            ],
        },
    ]
}


@app.route("/api/next-problem", methods=["POST"])
def next_problem():
    body = request.get_json(silent=True) or {}
    topic = body.get("topic", "array")
    user_history = body.get("user_history", [])

    difficulty_result = agents.get_next_problem(topic, user_history)
    if "error" in difficulty_result:
        return jsonify(difficulty_result), 500

    difficulty = difficulty_result.get("difficulty", "EASY")
    reason = difficulty_result.get("reason", "")

    solved_ids = {entry.get("id") for entry in user_history if entry.get("id") is not None}

    try:
        problems = leetcode_api.get_problems_by_topic(topic, difficulty)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    for problem in problems:
        if problem["id"] not in solved_ids:
            return jsonify(
                {
                    "problem": problem,
                    "difficulty_chosen": difficulty,
                    "reason": reason,
                }
            )

    return jsonify(
        {
            "problem": None,
            "difficulty_chosen": difficulty,
            "reason": reason,
            "message": "No unsolved problems found for this topic and difficulty.",
        }
    )


@app.route("/api/analyze", methods=["POST"])
def analyze():
    body = request.get_json(silent=True) or {}
    result = agents.analyze_solution(
        problem_title=body.get("problem_title", ""),
        problem_description=body.get("problem_description", ""),
        user_code=body.get("user_code", ""),
    )
    status = 500 if "error" in result else 200
    return jsonify(result), status


@app.route("/api/hint", methods=["POST"])
def hint():
    body = request.get_json(silent=True) or {}
    result = agents.get_hint(
        problem_title=body.get("problem_title", ""),
        problem_description=body.get("problem_description", ""),
        user_code=body.get("user_code", ""),
        hint_level=body.get("hint_level", 1),
    )
    status = 500 if "error" in result else 200
    return jsonify(result), status


@app.route("/api/pattern-insight", methods=["POST"])
def pattern_insight():
    body = request.get_json(silent=True) or {}
    result = agents.get_pattern_insight(
        problem_title=body.get("problem_title", ""),
        user_code=body.get("user_code", ""),
        topic=body.get("topic", ""),
    )
    status = 500 if "error" in result else 200
    return jsonify(result), status


@app.route("/api/weekly-plan", methods=["POST"])
def weekly_plan():
    body = request.get_json(silent=True) or {}
    result = agents.get_weekly_plan(
        user_history=body.get("user_history", []),
        weak_topics=body.get("weak_topics", []),
    )
    status = 500 if "error" in result else 200
    return jsonify(result), status


@app.route("/api/topics", methods=["GET"])
def topics():
    return jsonify(TOPIC_ROADMAP)


@app.route("/api/problem-detail", methods=["POST"])
def problem_detail():
    body = request.get_json(silent=True) or {}
    title_slug = body.get("title_slug") or body.get("titleSlug") or ""
    if not title_slug:
        return jsonify({"error": "title_slug is required"}), 400
    try:
        detail = leetcode_api.get_problem_detail(title_slug)
        return jsonify(detail)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
