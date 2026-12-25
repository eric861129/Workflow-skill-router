import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "starter" / "v2" / "workflow-skill-router"
TARGET = ROOT / "plugins" / "workflow-skill-router" / "skills" / "workflow-skill-router"
CLAUDE_SKILL = (
    ROOT / "plugins/claude-code/workflow-skill-router/skills/workflow-skill-router/SKILL.md"
)
SKILL_FILES = (
    Path("SKILL.md"),
    Path("assets/personal-routing-profile.example.json"),
    Path("assets/workspace-routing-profile.example.json"),
    Path("assets/memory-policy.disabled.example.yaml"),
    Path("assets/memory-policy.reviewed.example.yaml"),
    Path("assets/memory-policy.automatic.example.yaml"),
    Path("references/evaluation-boundary.md"),
    Path("references/goal-protocol.md"),
    Path("references/personal-routing-profiles.md"),
    Path("references/routing-protocol.md"),
)


class SkillSourceSyncTests(unittest.TestCase):
    def test_plugin_skill_is_byte_identical_to_the_canonical_starter(self) -> None:
        actual = tuple(
            sorted(path.relative_to(TARGET) for path in TARGET.rglob("*") if path.is_file())
        )
        self.assertEqual(tuple(sorted(SKILL_FILES)), actual)
        for relative in SKILL_FILES:
            self.assertEqual(
                (SOURCE / relative).read_bytes(),
                (TARGET / relative).read_bytes(),
                relative.as_posix(),
            )

    def test_sync_script_runs_and_leaves_a_synchronized_copy_unchanged(self) -> None:
        before = {relative: (TARGET / relative).read_bytes() for relative in SKILL_FILES}
        result = subprocess.run(
            [sys.executable, str(TARGET.parents[1] / "scripts" / "sync-skill.py")],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        self.assertEqual(0, result.returncode, result.stderr)
        for relative, content in before.items():
            self.assertEqual(content, (TARGET / relative).read_bytes(), relative.as_posix())

    def test_skill_instructions_stay_within_their_context_budget(self) -> None:
        # Hosts load SKILL.md on every activation; details belong in on-demand references.
        for path in (SOURCE / "SKILL.md", CLAUDE_SKILL):
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertLess(len(path.read_bytes()), 5_200)

    def test_claude_code_skill_states_the_same_routing_rules(self) -> None:
        def rules(path: Path) -> str:
            text = path.read_text(encoding="utf-8")
            return text[text.index("## 1. "):text.index("- system、developer、safety")]

        self.assertEqual(rules(SOURCE / "SKILL.md"), rules(CLAUDE_SKILL))

    def test_canonical_skill_states_the_consent_and_reporting_contract(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        protocol = (SOURCE / "references/routing-protocol.md").read_text(
            encoding="utf-8"
        )
        combined = skill + "\n" + protocol
        self.assertIn("未指定 SKILL", combined)
        self.assertIn("不為 Router 自己推薦的輔助 SKILL 額外詢問同意", combined)
        self.assertIn("使用者指定 SKILL", combined)
        self.assertIn("新增推薦支援前必須取得 scoped consent", combined)
        self.assertIn("執行前宣告預計使用的 SKILL", combined)
        self.assertIn("完成後列出實際使用的 SKILL", combined)

    def test_only_a_skill_named_by_the_user_locks_the_route(self) -> None:
        # Hosts always load SKILL.md but read references on demand, so the rule must be in both.
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        protocol = (SOURCE / "references/routing-protocol.md").read_text(
            encoding="utf-8"
        )
        for name, text in (("SKILL.md", skill), ("routing-protocol.md", protocol)):
            with self.subTest(file=name):
                rule = next(
                    (line for line in text.splitlines() if "SKILL 名稱或 ID 才算指定" in line),
                    "",
                )
                for not_a_lock in ("任務條件", "能力清單", "Profile", "不可用"):
                    self.assertIn(not_a_lock, rule)
                self.assertIn("`auto`", text)
                self.assertIn("`explicit-locked`", text)
        self.assertIn("指回先前點名的 SKILL，仍算指定", protocol)

    def test_canonical_skill_defines_generic_capability_mapping_contract(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        protocol = (SOURCE / "references/routing-protocol.md").read_text(
            encoding="utf-8"
        )
        combined = skill + "\n" + protocol
        self.assertIn("description、domains、stages、availability", combined)
        self.assertIn("目前決策瓶頸", combined)
        self.assertIn("第一個可執行 Phase", combined)
        self.assertIn("`availability` 是 activation gate", combined)
        self.assertIn("保留 intended SKILL", combined)
        self.assertIn("不得把 workflow-skill-router 自己當成預設 Primary", combined)

    def test_canonical_skill_scopes_support_to_current_execution_boundary(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        routing = (SOURCE / "references/routing-protocol.md").read_text(
            encoding="utf-8"
        )
        goal = (SOURCE / "references/goal-protocol.md").read_text(encoding="utf-8")
        combined = "\n".join((skill, routing, goal))

        self.assertIn("目前 Phase 與 immediate exit gate", combined)
        self.assertIn("未來 Phase 的能力不得提前列入目前 support_skills", combined)
        self.assertIn("未來 Work Item 的 SKILL 只能記在計畫", combined)
        self.assertIn("進入該 Work Item 時重新路由", combined)

    def test_canonical_skill_gives_deterministic_phase_goal_and_unavailable_recipes(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        routing = (SOURCE / "references/routing-protocol.md").read_text(
            encoding="utf-8"
        )
        goal = (SOURCE / "references/goal-protocol.md").read_text(encoding="utf-8")
        combined = "\n".join((skill, routing, goal))

        self.assertIn("目前 route = 目前 Phase Primary + immediate exit gate support", combined)
        self.assertIn("Phase transition 後建立新 route", combined)
        self.assertIn("Goal 規劃 Work Item", combined)
        self.assertIn("fallback 不得改寫 primary_skill 或塞入 support_skills", combined)

    def test_canonical_skill_distinguishes_exit_gate_definition_from_support_activation(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        routing = (SOURCE / "references/routing-protocol.md").read_text(
            encoding="utf-8"
        )
        combined = "\n".join((skill, routing))

        self.assertIn(
            "只有必須在目前 Phase 結束前實際啟用的能力，才可列入 support_skills",
            combined,
        )
        self.assertIn(
            "定義、描述或規劃 exit evidence 不等於啟用 verification SKILL",
            combined,
        )
        self.assertIn(
            "若 Primary 能自行完成目前 Phase 與 exit gate 定義，support_skills 必須為空",
            combined,
        )

    def test_canonical_skill_defines_consent_transition_output_shape(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        routing = (SOURCE / "references/routing-protocol.md").read_text(
            encoding="utf-8"
        )
        combined = "\n".join((skill, routing))

        self.assertIn(
            "`proposal-required` 時，support_skills 必須列出具體提案集合",
            combined,
        )
        self.assertIn(
            "這些項目在 `approved` 前只是 proposed，不是 activated",
            combined,
        )
        self.assertIn("`approved` 時保留相同 support_skills", combined)
        self.assertIn("`rejected` 時清空 support_skills", combined)

    def test_canonical_skill_preserves_user_owned_skill_tree_customization(self) -> None:
        skill = (SOURCE / "SKILL.md").read_text(encoding="utf-8")
        profiles = (SOURCE / "references/personal-routing-profiles.md").read_text(
            encoding="utf-8"
        )
        combined = skill + "\n" + profiles

        for marker in (
            "Personal Routing Profile",
            ".codex/workflow-skill-router.json",
            "workspace profile > personal profile > built-in",
            "使用者當次明確指定 SKILL",
            "Runtime Capability Discovery",
            "intended-unverified",
            "skill-only-fallback",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, combined)

    def test_profile_example_is_a_strict_non_executable_skill_tree(self) -> None:
        import json

        profile = json.loads(
            (SOURCE / "assets/personal-routing-profile.example.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual("workflow-skill-router/routing-profile", profile["schema_id"])
        self.assertEqual("personal", profile["scope"])
        self.assertNotIn("instructions", profile)
        self.assertTrue(all(
            len(phase["support_skill_ids"]) <= 3
            for rule in profile["rules"]
            for phase in rule["route"]["skill_tree"]
        ))

        workspace = json.loads(
            (SOURCE / "assets/workspace-routing-profile.example.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual("workspace:api-delivery", workspace["profile_id"])
        self.assertEqual("workspace", workspace["scope"])
        self.assertNotIn("instructions", workspace)

    def test_memory_policy_examples_are_packaged_and_default_off_capable(self) -> None:
        from workflow_skill_router.memory.policy import decode_policy_text

        expected = ("disabled", "reviewed", "automatic")
        actual = []
        for name in (
            "memory-policy.disabled.example.yaml",
            "memory-policy.reviewed.example.yaml",
            "memory-policy.automatic.example.yaml",
        ):
            source = SOURCE / "assets" / name
            target = TARGET / "assets" / name
            self.assertEqual(source.read_bytes(), target.read_bytes(), name)
            policy = decode_policy_text(source.read_text("utf-8"), format="yaml")
            actual.append(policy.mode.value)
            self.assertEqual("personal", policy.scope.value)
        self.assertEqual(expected, tuple(actual))


if __name__ == "__main__":
    unittest.main()
