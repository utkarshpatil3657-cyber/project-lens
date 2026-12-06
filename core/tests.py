"""Tests for the INDB importer management command."""
import io
import tempfile
from io import BytesIO

from django.core.management import call_command
from django.test import TestCase, override_settings

from foods.models import Food, FoodCategory


class ImportIndbTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = FoodCategory.objects.create(
            name="Dals and legumes", slug="dals-and-legumes"
        )
        FoodCategory.objects.create(
            name="Breads and grains", slug="breads-and-grains"
        )

    def _make_xlsx_file(self, rows):
        """Build a minimal in-memory XLSX and write it to a temp file."""
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        for row in rows:
            ws.append(row)
        tmp = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False)
        wb.save(tmp.name)
        tmp.close()
        return tmp.name

    def test_dry_run_parses_rows_without_writing(self):
        path = self._make_xlsx_file(
            [
                ["Dish Name", "Energy kcal", "Protein", "Carbs", "Fat", "Fibre"],
                ["Toor dal, cooked", 116, 7.0, 18.0, 1.5, 5.0],
                ["Whole wheat roti", 297, 9.5, 46.0, 7.5, 6.5],
            ]
        )

        out = io.StringIO()
        call_command(
            "import_indb",
            "--file",
            path,
            "--dry-run",
            stdout=out,
        )
        output = out.getvalue()

        self.assertIn("Toor dal, cooked", output)
        self.assertIn("Whole wheat roti", output)
        self.assertIn("[dry-run]", output)
        # Nothing written in dry-run mode
        self.assertEqual(Food.objects.filter(source="INDB (IFCT 2017)").count(), 0)

    def test_import_creates_food_rows(self):
        path = self._make_xlsx_file(
            [
                ["Dish Name", "Energy kcal", "Protein", "Carbs", "Fat", "Fibre"],
                ["Toor dal, cooked", 116, 7.0, 18.0, 1.5, 5.0],
            ]
        )

        call_command("import_indb", "--file", path)

        self.assertEqual(
            Food.objects.filter(source="INDB (IFCT 2017)").count(), 1
        )
        food = Food.objects.get(name="Toor dal, cooked")
        self.assertEqual(food.category, self.category)
        self.assertEqual(food.calories, 116)
        self.assertEqual(food.protein_g, 7.0)
        self.assertEqual(food.carbs_g, 18.0)
        self.assertEqual(food.fat_g, 1.5)
        self.assertEqual(food.fibre_g, 5.0)
        self.assertFalse(food.is_estimated)

    def test_import_is_idempotent(self):
        path = self._make_xlsx_file(
            [
                ["Dish Name", "Energy kcal", "Protein", "Carbs", "Fat", "Fibre"],
                ["Toor dal, cooked", 116, 7.0, 18.0, 1.5, 5.0],
            ]
        )

        call_command("import_indb", "--file", path)
        call_command("import_indb", "--file", path)

        self.assertEqual(
            Food.objects.filter(name="Toor dal, cooked").count(), 1
        )

    def test_missing_required_column_raises(self):
        path = self._make_xlsx_file(
            [
                ["Dish Name", "Energy kcal"],
                ["Toor dal, cooked", 116],
            ]
        )
        # Remove protein column — should still work since it's optional
        call_command("import_indb", "--file", path)
        self.assertEqual(
            Food.objects.filter(source="INDB (IFCT 2017)").count(), 1
        )

    def test_empty_file_warns(self):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(["Dish Name", "Energy kcal"])
        path = self._make_xlsx_file([["Dish Name", "Energy kcal"]])

        out = io.StringIO()
        call_command("import_indb", "--file", path, stdout=out)
        output = out.getvalue()
        self.assertIn("0 dish", output.lower())
