"""
ParkSmart — UI Components Unit Tests
====================================
Verifies component instantiation and state updates headlessly.
Follows TQM Q09 (Reduce Bugs).
"""

import unittest
import tkinter as tk
import customtkinter as ctk
from ui.components.stat_card import StatCard
from ui.components.vector_chart import DonutChart, BarChart
from ui.components.toast import Toast


class TestUIComponents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create hidden root window for headless testing
        cls.root = ctk.CTk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_stat_card_lifecycle(self):
        card = StatCard(self.root, title="Total Revenue", value="₹1,250", icon="💰", badge_text="+15%")
        self.assertEqual(card.title_label.cget("text"), "TOTAL REVENUE")
        self.assertEqual(card.value_label.cget("text"), "₹1,250")

        # Dynamic update
        card.update_value("₹2,500", "+25%")
        self.assertEqual(card.value_label.cget("text"), "₹2,500")

    def test_donut_chart_data(self):
        chart = DonutChart(self.root, title="Occupancy Test")
        chart.set_data({
            "Available": (12, "#10B981"),
            "Occupied": (8, "#EF4444")
        })
        self.assertEqual(len(chart.data), 2)
        self.assertEqual(chart.data["Available"][0], 12)

    def test_bar_chart_data(self):
        chart = BarChart(self.root, title="Revenue Test")
        chart.set_data(["Mon", "Tue", "Wed"], [100, 250, 400], bar_color="#3B82F6")
        self.assertEqual(len(chart.categories), 3)
        self.assertEqual(len(chart.values), 3)

    def test_toast_component(self):
        toast = Toast(self.root, message="Vehicle checked out successfully", level="success", duration_ms=0)
        self.assertIn("Vehicle checked out", toast.label.cget("text"))


if __name__ == "__main__":
    unittest.main()

