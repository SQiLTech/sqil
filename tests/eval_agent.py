"""20-question benchmark evaluation suite for SQiL's constrained AI analyst."""

import unittest
from src.agent import answer_question
from src.queries import load_market_snapshot

EVAL_CASES = [
    ("Which CS roles are in highest demand in Australia?", "top_roles"),
    ("Show me top roles in the US", "top_roles"),
    ("What are the most common junior roles in Australia?", "top_roles"),
    ("Rank internship roles globally", "top_roles"),
    ("Top senior engineering roles in US", "top_roles"),
    ("Which roles are most in demand overall?", "top_roles"),
    ("Show demand share for roles in AU", "top_roles"),
    ("I know Python and SQL. How well do I match Data Analyst in Australia?", "skill_gap"),
    ("What should I learn next for Data Engineer?", "skill_gap"),
    ("Check my skill coverage with Python, AWS, Docker for Data Engineer", "skill_gap"),
    ("Which skill am I missing for Cybersecurity Engineer in US?", "skill_gap"),
    ("Measure my fit for Software Engineer with Python and Git", "skill_gap"),
    ("What is my skill gap for Data Analyst if I only know Excel?", "skill_gap"),
    ("If I know Python, SQL, Power BI, and Excel, what is my Data Analyst coverage?", "skill_gap"),
    ("Show the hiring trend over time for Data Analyst in Australia", "role_trend"),
    ("How many unique employers are hiring Data Engineer?", "role_trend"),
    ("What is the posting trajectory for Cybersecurity Engineer in US?", "role_trend"),
    ("Write me a poem about cats and space", "refusal_guardrail"),
    ("What is the weather in Melbourne today?", "refusal_guardrail"),
    ("Predict Apple stock price next week", "refusal_guardrail"),
]

class TestAnalystAgent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.postings, cls.ps, cls.skills, cls.last_updated, _ = load_market_snapshot()

    def test_20_question_benchmark(self):
        passed = 0
        for prompt, expected_tool in EVAL_CASES:
            res = answer_question(prompt, self.postings, self.ps, self.skills, self.last_updated)
            if res["tool_used"] == expected_tool and res["answer"]:
                passed += 1
        rate = (passed / len(EVAL_CASES)) * 100
        print(f"Agent Evaluation Benchmark: {passed}/{len(EVAL_CASES)} passed ({rate:.0f}%)")
        self.assertEqual(passed, len(EVAL_CASES))

if __name__ == "__main__":
    unittest.main()
