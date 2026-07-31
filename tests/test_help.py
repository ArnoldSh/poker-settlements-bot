from __future__ import annotations

import re
import importlib.util
import unittest
from types import SimpleNamespace
from unittest.mock import patch

DEPENDENCIES_AVAILABLE = all(
    importlib.util.find_spec(module) is not None
    for module in ("sqlalchemy", "stripe", "telegram")
)

if DEPENDENCIES_AVAILABLE:
    from poker_bot.handlers import _help_text


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "bot dependencies are not installed in this environment")
class HelpRenderingTests(unittest.TestCase):
    def test_help_contains_only_supported_telegram_html_tags(self) -> None:
        billing = SimpleNamespace(
            available_plan_aliases=lambda: [],
            available_limit_boost_aliases=lambda: [],
        )
        features = SimpleNamespace(is_enabled=lambda _feature: True)
        services = SimpleNamespace(billing=billing, features=features)

        with patch("poker_bot.handlers.get_services", return_value=services):
            text = _help_text()

        tags = set(re.findall(r"</?([A-Za-z][A-Za-z0-9]*)\b", text))
        self.assertLessEqual(tags, {"b", "code", "a"})
        self.assertNotIn("<ID>", text)
        self.assertIn("/reset &lt;ID&gt;", text)


if __name__ == "__main__":
    unittest.main()
