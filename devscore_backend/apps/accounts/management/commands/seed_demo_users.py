"""Idempotently create the three demo accounts used by one-click demo login."""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import CandidateProfile, User
from apps.assessments.models import Assessment
from apps.assessments.services import (
    create_assessment,
    publish_assessment,
    set_assessment_questions,
)
from apps.companies.models import Company
from apps.problems.models import MCQOption, Problem, TestCase
from apps.problems.services import resolve_tags

SAMPLE_CANDIDATE_PROFILE = {
    "headline": "Full-stack developer",
    "bio": (
        "Demo candidate exploring DevScore assessments. This profile is "
        "read-only because demo accounts are shared."
    ),
    "skills": ["Python", "Django", "React", "TypeScript"],
    "experience": [
        {
            "company": "Demo Labs",
            "title": "Software Developer",
            "start_date": "2023-01",
            "end_date": None,
            "current": True,
            "description": "Building web applications and APIs.",
        }
    ],
    "links": [{"label": "GitHub", "url": "https://github.com/example"}],
}

SAMPLE_COMPANY_PROFILE = {
    "name": "DevScore Demo Company",
    "website": "https://example.com",
    "industry": "Software",
    "size": Company.Size.ELEVEN_TO_FIFTY,
    "description": (
        "Sample company for exploring DevScore assessments and candidate "
        "evaluation."
    ),
}


DEMO_PROBLEMS: list[dict[str, Any]] = [
    {
        "type": Problem.Type.CODING,
        "title": "Two Sum",
        "difficulty": Problem.Difficulty.EASY,
        "points": 100,
        "statement": (
            "Given an array of integers nums and an integer target, return "
            "the indices of the two numbers that add up to target.\n\n"
            "Each input has exactly one solution, and you may not use the "
            "same element twice."
        ),
        "constraints": (
            "- 2 <= nums.length <= 10^4\n"
            "- Exactly one valid answer exists."
        ),
        "tags": ["arrays", "hash-table"],
        "allowed_languages": ["python", "javascript"],
        "starter_code": {
            "python": "def two_sum(nums, target):\n    pass\n",
            "javascript": "function twoSum(nums, target) {\n}\n",
        },
        "time_limit_ms": 2000,
        "memory_limit_mb": 256,
        "test_cases": [
            {
                "input": "[2, 7, 11, 15]\n9",
                "expected_output": "[0, 1]",
                "is_sample": True,
                "weight": 1,
            },
            {
                "input": "[3, 2, 4]\n6",
                "expected_output": "[1, 2]",
                "is_sample": True,
                "weight": 1,
            },
            {
                "input": "[3, 3]\n6",
                "expected_output": "[0, 1]",
                "is_sample": False,
                "weight": 2,
            },
            {
                "input": "[-1, -2, -3, -4, -5]\n-8",
                "expected_output": "[2, 4]",
                "is_sample": False,
                "weight": 3,
            },
        ],
    },
    {
        "type": Problem.Type.CODING,
        "title": "Balanced Brackets",
        "difficulty": Problem.Difficulty.MEDIUM,
        "points": 250,
        "statement": (
            "Given a string containing only the characters ()[]{} determine "
            "whether the brackets are balanced.\n\nA string is balanced when "
            "every closing bracket matches the most recent unmatched opening "
            "bracket of the same type."
        ),
        "constraints": "- 1 <= s.length <= 10^5",
        "tags": ["strings", "stack"],
        "allowed_languages": ["python", "java", "cpp"],
        "starter_code": {
            "python": "def is_balanced(s):\n    pass\n",
            "java": (
                "class Solution {\n"
                "    boolean isBalanced(String s) {\n"
                "        return false;\n"
                "    }\n"
                "}\n"
            ),
            "cpp": "bool isBalanced(const std::string& s) {\n    return false;\n}\n",
        },
        "time_limit_ms": 3000,
        "memory_limit_mb": 256,
        "test_cases": [
            {
                "input": "()[]{}",
                "expected_output": "true",
                "is_sample": True,
                "weight": 1,
            },
            {
                "input": "([)]",
                "expected_output": "false",
                "is_sample": False,
                "weight": 2,
            },
            {
                "input": "{[()()]}",
                "expected_output": "true",
                "is_sample": False,
                "weight": 3,
            },
        ],
    },
    {
        "type": Problem.Type.MCQ,
        "title": "HTTP Status Codes",
        "difficulty": Problem.Difficulty.EASY,
        "points": 50,
        "statement": (
            "Which HTTP status code indicates that the requested resource "
            "could not be found?"
        ),
        "tags": ["web", "http"],
        "allow_multiple_answers": False,
        "options": [
            {"text": "200 OK", "is_correct": False},
            {"text": "301 Moved Permanently", "is_correct": False},
            {"text": "404 Not Found", "is_correct": True},
            {"text": "500 Internal Server Error", "is_correct": False},
        ],
    },
    {
        "type": Problem.Type.MCQ,
        "title": "SQL JOIN Types",
        "difficulty": Problem.Difficulty.MEDIUM,
        "points": 100,
        "statement": (
            "Select all join types that return every row from the left table, "
            "even when there is no matching row in the right table."
        ),
        "tags": ["sql", "databases"],
        "allow_multiple_answers": True,
        "options": [
            {"text": "INNER JOIN", "is_correct": False},
            {"text": "LEFT JOIN", "is_correct": True},
            {"text": "LEFT OUTER JOIN", "is_correct": True},
            {"text": "CROSS JOIN", "is_correct": False},
        ],
    },
    {
        "type": Problem.Type.WRITTEN,
        "title": "Design a Rate Limiter",
        "difficulty": Problem.Difficulty.HARD,
        "points": 300,
        "statement": (
            "Describe how you would design a distributed rate limiter for a "
            "public API. Compare fixed-window, sliding-window and token-bucket "
            "approaches, and explain how you would store counters."
        ),
        "tags": ["system-design", "api"],
    },
]


DEMO_ASSESSMENT_TITLE = "Full-Stack Screening"
DEMO_ASSESSMENT_PROBLEM_TITLES = [
    "Two Sum",
    "HTTP Status Codes",
    "SQL JOIN Types",
    "Design a Rate Limiter",
]


def _seed_demo_problems(company: Company) -> None:
    for spec in DEMO_PROBLEMS:
        problem, created = Problem.all_objects.get_or_create(
            company=company,
            title=spec["title"],
            defaults={
                "type": spec["type"],
                "statement": spec["statement"],
                "constraints": spec.get("constraints", ""),
                "difficulty": spec["difficulty"],
                "points": spec["points"],
                "allowed_languages": spec.get("allowed_languages", []),
                "starter_code": spec.get("starter_code", {}),
                "time_limit_ms": spec.get("time_limit_ms", 2000),
                "memory_limit_mb": spec.get("memory_limit_mb", 256),
                "allow_multiple_answers": spec.get(
                    "allow_multiple_answers", False
                ),
            },
        )
        if not created:
            continue
        problem.tags.set(resolve_tags(spec.get("tags", [])))
        if spec.get("options"):
            MCQOption.objects.bulk_create(
                [
                    MCQOption(
                        problem=problem,
                        text=option["text"],
                        is_correct=option["is_correct"],
                        order=index,
                    )
                    for index, option in enumerate(spec["options"])
                ]
            )
        if spec.get("test_cases"):
            TestCase.objects.bulk_create(
                [
                    TestCase(
                        problem=problem,
                        input=case["input"],
                        expected_output=case["expected_output"],
                        is_sample=case["is_sample"],
                        weight=case["weight"],
                    )
                    for case in spec["test_cases"]
                ]
            )


def _seed_demo_assessment(company: Company) -> None:
    if Assessment.all_objects.filter(
        company=company,
        title=DEMO_ASSESSMENT_TITLE,
    ).exists():
        return
    problems_by_title = {
        problem.title: problem
        for problem in Problem.objects.filter(
            company=company,
            title__in=DEMO_ASSESSMENT_PROBLEM_TITLES,
        )
    }
    ordered_problems = [
        problems_by_title[title]
        for title in DEMO_ASSESSMENT_PROBLEM_TITLES
        if title in problems_by_title
    ]
    if not ordered_problems:
        return
    recruiter = company.owner
    detail = create_assessment(
        recruiter,
        company,
        {
            "title": DEMO_ASSESSMENT_TITLE,
            "instructions": (
                "Complete all questions within the time limit. Coding answers "
                "are judged against sample and hidden test cases."
            ),
            "duration_minutes": 90,
            "pass_mark": 350,
            "shuffle_questions": False,
            "shuffle_options": False,
        },
        ip="seed",
    )
    assessment = Assessment.objects.get(pk=detail["id"], company=company)
    set_assessment_questions(
        recruiter,
        company,
        assessment,
        [
            {"problem_id": problem.id, "points": problem.points}
            for problem in ordered_problems
        ],
        ip="seed",
    )
    publish_assessment(recruiter, company, assessment, ip="seed")


class Command(BaseCommand):
    help = "Create or refresh the seeded Admin, Recruiter and Candidate demo users."

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        password = settings.DEMO_PASSWORD
        accounts = [
            (settings.DEMO_ADMIN_EMAIL, User.Role.ADMIN, "Demo", "Admin", True),
            (
                settings.DEMO_RECRUITER_EMAIL,
                User.Role.RECRUITER,
                "Demo",
                "Recruiter",
                False,
            ),
            (
                settings.DEMO_CANDIDATE_EMAIL,
                User.Role.CANDIDATE,
                "Demo",
                "Candidate",
                False,
            ),
        ]

        for email, role, first_name, last_name, is_staff in accounts:
            normalized = email.strip().lower()
            user, _created = User.objects.get_or_create(
                email=normalized,
                defaults={
                    "role": role,
                    "first_name": first_name,
                    "last_name": last_name,
                    "is_staff": is_staff,
                    "is_superuser": is_staff,
                    "is_verified": True,
                    "is_active": True,
                    "is_demo": True,
                },
            )
            user.role = role
            user.first_name = first_name
            user.last_name = last_name
            user.is_staff = is_staff
            user.is_superuser = is_staff
            user.is_verified = True
            user.is_active = True
            user.is_demo = True
            user.set_password(password)
            user.save()

            if role == User.Role.CANDIDATE:
                CandidateProfile.objects.get_or_create(
                    user=user,
                    defaults=dict(SAMPLE_CANDIDATE_PROFILE),
                )
            elif role == User.Role.RECRUITER:
                company, _ = Company.objects.get_or_create(
                    owner=user,
                    defaults={**SAMPLE_COMPANY_PROFILE, "credit_balance": 3},
                )
                _seed_demo_problems(company)
                _seed_demo_assessment(company)
            self.stdout.write(
                self.style.SUCCESS(f"Demo {role} account ready: {normalized}")
            )
