import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def documented_required_strategy_fields():
    text = (ROOT / "research/SCHEMAS.md").read_text()
    start = text.index("Required strategy fields:")
    after_heading = text[start + len("Required strategy fields:"):]
    section = next(
        (
            block
            for block in after_heading.split("\n\n")
            if any(line.startswith("- `") for line in block.splitlines())
        ),
        "",
    )
    return {
        line.removeprefix("- `").removesuffix("`")
        for line in section.splitlines()
        if line.startswith("- `")
    }


class RegistrySchemaTests(unittest.TestCase):
    def test_enabled_strategies_include_documented_required_fields(self):
        registry = json.loads((ROOT / "config/strategy_registry.json").read_text())
        required = documented_required_strategy_fields()
        self.assertTrue(required, 'SCHEMAS.md required-fields section parsed empty — fix the parser or the doc')

        missing_by_strategy = {}
        for strategy in registry.get("strategies", []):
            if strategy.get("enabled"):
                missing = sorted(required - set(strategy))
                if missing:
                    missing_by_strategy[strategy.get("id", "<unknown>")] = missing

        self.assertEqual(missing_by_strategy, {})


if __name__ == "__main__":
    unittest.main()
