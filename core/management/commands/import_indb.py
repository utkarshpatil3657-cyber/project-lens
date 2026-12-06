"""Import the Indian Nutrient Databank (INDB) spreadsheet into NutriLife.

Usage:

    python manage.py import_indb --file path/to/INDB.xlsx

The INDB (IFCT 2017) is published by the Indian Council of Medical Research
and mirrored at https://github.com/lindsayjaacks/Indian-Nutrient-Databank-INDB-

The command is idempotent: rows are matched by dish name with
``update_or_create``, so existing seeded foods and barcodes remain intact.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from foods.models import Food, FoodCategory

# Column name aliases -> NutriLife field. INDB headers vary by release; we try
# several spellings for each field.
COLUMN_ALIASES = {
    "name": ["dish name", "dish_name", "food name", "food_name", "name", "dish"],
    "energy": ["energy kcal", "energy_kcal", "energy (kcal)", "kcal", "calories"],
    "protein": ["protein", "protein g", "protein_g", "protein (g)"],
    "carbs": ["carbohydrate", "carbohydrate g", "carbs", "carbs g", "carbs_g"],
    "fat": ["fat", "fat g", "fat_g", "fat (g)", "total fat"],
    "fibre": ["fibre", "fiber", "fibre g", "fiber g", "fibre_g", "fiber_g"],
    "serving_size": ["serving size", "serving_size", "serving size g", "portion"],
    "serving_label": ["serving label", "serving_label", "portion label"],
}

# Keyword -> category slug. First match wins.
CATEGORY_KEYWORDS = [
    ("roti", "breads-and-grains"),
    ("paratha", "breads-and-grains"),
    ("dosa", "breads-and-grains"),
    ("idli", "breads-and-grains"),
    ("poha", "breads-and-grains"),
    ("upma", "breads-and-grains"),
    ("bread", "breads-and-grains"),
    ("rice", "rice-and-millets"),
    ("biryani", "rice-and-millets"),
    ("khichdi", "rice-and-millets"),
    ("pulao", "rice-and-millets"),
    ("dal", "dals-and-legumes"),
    ("rajma", "dals-and-legumes"),
    ("chole", "dals-and-legumes"),
    ("sambar", "dals-and-legumes"),
    ("chana", "dals-and-legumes"),
    ("kidney", "dals-and-legumes"),
    ("sabzi", "vegetables"),
    ("palak", "vegetables"),
    ("spinach", "vegetables"),
    ("potato", "vegetables"),
    ("vegetable", "vegetables"),
    ("paneer", "paneer-and-dairy"),
    ("curd", "paneer-and-dairy"),
    ("yogurt", "paneer-and-dairy"),
    ("yoghurt", "paneer-and-dairy"),
    ("milk", "paneer-and-dairy"),
    ("ghee", "paneer-and-dairy"),
    ("egg", "eggs-and-meat"),
    ("chicken", "eggs-and-meat"),
    ("fish", "eggs-and-meat"),
    ("mutton", "eggs-and-meat"),
    ("banana", "fruits"),
    ("apple", "fruits"),
    ("mango", "fruits"),
    ("orange", "fruits"),
    ("samosa", "breakfast-and-snacks"),
    ("dhokla", "breakfast-and-snacks"),
    ("chilla", "breakfast-and-snacks"),
    ("almond", "breakfast-and-snacks"),
    ("chai", "breakfast-and-snacks"),
    ("lassi", "beverages"),
    ("coconut water", "beverages"),
]


def _find_column(headers, aliases):
    """Return the header that matches one of the aliases (case-insensitive)."""
    lower = [h.strip().lower() for h in headers]
    for alias in aliases:
        if alias in lower:
            return lower.index(alias)
    return None


def _to_decimal(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def _category_for(name, categories):
    """Best-guess FoodCategory by keyword matching against the dish name."""
    key = (name or "").lower()
    for keyword, slug in CATEGORY_KEYWORDS:
        if keyword in key:
            return categories.get(slug)
    # Fall back to the first category if nothing matches.
    return next(iter(categories.values())) if categories else None


class Command(BaseCommand):
    help = "Import INDB (IFCT 2017) dishes from an XLSX spreadsheet."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            required=True,
            help="Path to the INDB.xlsx file.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Maximum number of rows to import (for testing).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Parse and report without writing to the database.",
        )

    def handle(self, *args, **options):
        file_path = Path(options["file"])
        if not file_path.exists():
            raise CommandError(f"File not found: {file_path}")

        try:
            from openpyxl import load_workbook
        except ImportError:
            raise CommandError("openpyxl is required. pip install openpyxl")

        categories = {
            cat.slug: cat for cat in FoodCategory.objects.all()
        }
        if not categories:
            raise CommandError(
                "No FoodCategory rows exist. Run `python manage.py seed_data` first."
            )

        workbook = load_workbook(file_path, read_only=True, data_only=True)
        sheet = workbook.active

        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            self.stdout.write(self.style.WARNING("The spreadsheet is empty."))
            return

        headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        col_idx = {field: _find_column(headers, aliases) for field, aliases in COLUMN_ALIASES.items()}

        missing = [f for f, i in col_idx.items() if i is None and f in ("name", "energy")]
        if missing:
            raise CommandError(
                f"Could not find required columns: {', '.join(missing)}. "
                f"Found headers: {headers}"
            )

        data_rows = rows[1:]
        if options["limit"]:
            data_rows = data_rows[: options["limit"]]

        imported = 0
        skipped = 0

        for row in data_rows:
            if not any(cell is not None and str(cell).strip() for cell in row):
                continue

            name = str(row[col_idx["name"]]).strip() if col_idx["name"] is not None else ""
            if not name:
                skipped += 1
                continue

            energy = _to_decimal(row[col_idx["energy"]]) if col_idx["energy"] is not None else None
            protein = _to_decimal(row[col_idx["protein"]]) if col_idx["protein"] is not None else Decimal("0")
            carbs = _to_decimal(row[col_idx["carbs"]]) if col_idx["carbs"] is not None else Decimal("0")
            fat = _to_decimal(row[col_idx["fat"]]) if col_idx["fat"] is not None else Decimal("0")
            fibre = _to_decimal(row[col_idx["fibre"]]) if col_idx["fibre"] is not None else Decimal("0")
            serving_size = _to_decimal(row[col_idx["serving_size"]]) if col_idx["serving_size"] is not None else Decimal("100")
            serving_label = (
                str(row[col_idx["serving_label"]]).strip()
                if col_idx["serving_label"] is not None
                else ""
            )
            if not serving_label and serving_size:
                serving_label = f"{serving_size} g"

            category = _category_for(name, categories)

            if options["dry_run"]:
                self.stdout.write(
                    f"[dry-run] {name} — {energy} kcal, P{protein}, C{carbs}, F{fat}, "
                    f"fibre {fibre}, serving {serving_label or serving_size}g → {category.name}"
                )
                imported += 1
                continue

            Food.objects.update_or_create(
                name=name,
                defaults={
                    "category": category,
                    "serving_label": serving_label or "100 g",
                    "serving_size_g": serving_size or Decimal("100"),
                    "calories": energy or Decimal("0"),
                    "protein_g": protein or Decimal("0"),
                    "carbs_g": carbs or Decimal("0"),
                    "fat_g": fat or Decimal("0"),
                    "fibre_g": fibre or Decimal("0"),
                    "diet_type": "vegetarian",
                    "source": "INDB (IFCT 2017)",
                    "is_estimated": False,
                    "is_active": True,
                },
            )
            imported += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {imported} dish{'' if imported == 1 else 's'} "
                f"({skipped} skipped)."
            )
        )
