from __future__ import annotations

import time
import unittest

from workflow_skill_router.profiles.keywords import matches_any_keyword


class ObjectiveKeywordTests(unittest.TestCase):
    def assert_matches(self, cases: dict[str, tuple[str, ...]], expected: bool) -> None:
        for keyword, objectives in cases.items():
            for objective in objectives:
                with self.subTest(keyword=keyword, objective=objective):
                    self.assertIs(expected, matches_any_keyword((keyword,), objective))

    def test_ascii_keywords_do_not_match_inside_other_words(self) -> None:
        self.assert_matches({
            "ui": ("Build the login page", "Write a user guide", "Require two reviewers"),
            "api": ("Set up rapid prototyping", "Hire a therapist app designer"),
            "test": ("Show the latest orders", "Run the contest page"),
            "port": ("Export the monthly report", "Improve support replies"),
            "doc": ("Add a docker image",),
            "log": ("Fix the login form", "Update the catalog"),
            "java": ("Upgrade the JavaScript bundle",),
        }, False)

    def test_words_inflections_and_compounds_still_match(self) -> None:
        self.assert_matches({
            "ui": ("Polish the UI", "Compare both UIs", "調整UI配色"),
            "api": ("Add an API", "Version our APIs", "Publish the OpenAPI file", "openapi lint",
                    "Refactor ApiCenter", "rename api_key", "建立API文件", "api2 rollout"),
            "test": ("testing the cart", "Add tests", "tested twice"),
            "plan": ("planning session", "planned work"),
            "migrate": ("migrating users", "a data migration", "migrated"),
            "deploy": ("deployment steps", "Deploys on Friday"),
            "category": ("merge categories",),
            "service": ("split the microservice", "OrderService cleanup"),
            "student api": ("the student-api route", "Student  API", "StudentApi client"),
            "c++": ("port the C++ module",),
            ".net": ("upgrade to .NET 10",),
        }, True)

    def test_text_without_word_spacing_keeps_substring_matching(self) -> None:
        self.assert_matches({"交付": ("準備交付文件",), "應用程式介面": ("設計應用程式介面規格",)}, True)
        self.assert_matches({"交付": ("準備文件",)}, False)

    def test_width_variants_are_normalized(self) -> None:
        self.assertTrue(matches_any_keyword(("ＡＰＩ",), "add an api"))
        self.assertTrue(matches_any_keyword(("api",), "新增ＡＰＩ"))

    def test_any_keyword_is_enough_and_no_keyword_never_matches(self) -> None:
        self.assertTrue(matches_any_keyword(("graphql", "rest"), "design a REST endpoint"))
        self.assertFalse(matches_any_keyword((), "anything"))

    def test_long_objectives_stay_fast(self) -> None:
        started = time.perf_counter()
        for text in ("a" * 4096, "api" * 1365, "open" * 1024, "- _" * 1365):
            matches_any_keyword(("student api", "category", "openapi"), text)
        self.assertLess(time.perf_counter() - started, 1.0)


if __name__ == "__main__":
    unittest.main()
