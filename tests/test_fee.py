from __future__ import annotations

import unittest
from decimal import Decimal

from poker_bot.domain import Game, calculate_fee


class FeeCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.game = Game()
        self.game.add_or_update("@dealer", Decimal("100"), Decimal("120"))
        self.game.add_or_update("@alice", Decimal("100"), Decimal("90"))
        self.game.add_or_update("@bob", Decimal("100"), Decimal("90"))

    def test_fixed_fee_is_charged_to_each_payer_and_excludes_participating_dealer(self) -> None:
        fee = calculate_fee(self.game, "fixed_per_player", Decimal("5"), "@dealer")

        self.assertIsNotNone(fee)
        assert fee is not None
        self.assertEqual(fee.total, Decimal("10.00"))
        self.assertEqual(
            [(item.frm, item.to, item.amount) for item in fee.transfers],
            [
                ("@alice", "@dealer", Decimal("5.00")),
                ("@bob", "@dealer", Decimal("5.00")),
            ],
        )

    def test_all_players_pay_when_dealer_is_absent(self) -> None:
        fee = calculate_fee(self.game, "fixed_per_player", Decimal("10"), "@owner")

        self.assertIsNotNone(fee)
        assert fee is not None
        self.assertEqual(fee.total, Decimal("30.00"))
        self.assertEqual([item.amount for item in fee.transfers], [Decimal("10.00")] * 3)

    def test_non_positive_fee_is_rejected(self) -> None:
        self.assertIsNone(calculate_fee(self.game, "fixed_per_player", Decimal("0"), "@owner"))
        self.assertIsNone(calculate_fee(self.game, "fixed_per_player", Decimal("-1"), "@owner"))

    def test_old_percentage_and_total_fixed_types_are_rejected(self) -> None:
        self.assertIsNone(calculate_fee(self.game, "percent", Decimal("5"), "@owner"))
        self.assertIsNone(calculate_fee(self.game, "fixed", Decimal("5"), "@owner"))


if __name__ == "__main__":
    unittest.main()
