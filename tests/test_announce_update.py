from __future__ import annotations

import importlib.util
import unittest

DEPENDENCIES_AVAILABLE = (
    importlib.util.find_spec("sqlalchemy") is not None
    and importlib.util.find_spec("stripe") is not None
)

if DEPENDENCIES_AVAILABLE:
    from poker_bot.handlers import _release_update_text


@unittest.skipUnless(DEPENDENCIES_AVAILABLE, "stripe/sqlalchemy dependencies are not installed in this environment")
class AnnounceUpdateRenderingTests(unittest.TestCase):
    def test_uses_notes_for_the_requested_commit(self) -> None:
        text = _release_update_text(
            "https://github.com/ArnoldSh/poker-settlements-bot/commit/ce8b182abc",
            "• Premium теперь действует на весь чат.\n• Добавлен game fee.",
        )

        self.assertIn("<code>ce8b182</code>", text)
        self.assertIn("Premium теперь действует на весь чат", text)
        self.assertIn("Добавлен game fee", text)
        self.assertNotIn("/stats показывает личную", text)

    def test_escapes_custom_notes_for_html(self) -> None:
        text = _release_update_text(
            "https://github.com/owner/repo/commit/abcdef123",
            "Исправлено <важное> & полезное",
        )

        self.assertIn("Исправлено &lt;важное&gt; &amp; полезное", text)

    def test_without_notes_uses_neutral_fallback(self) -> None:
        text = _release_update_text("https://github.com/owner/repo/commit/abcdef123")

        self.assertIn("Установлена новая версия бота", text)
        self.assertNotIn("/stats показывает личную", text)


if __name__ == "__main__":
    unittest.main()
