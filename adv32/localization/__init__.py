"""Translation management."""

from .database import DuplicateKeyError, TranslationDatabase
from .exporter import export_database, write_csv, write_json, write_jsonl
from .glossary import Glossary, Term
from .importer import ImportStats, import_rows, load_rows, rows_to_records
from .models import TranslationRow, make_id
from .validator import DatabaseReport, Problem, validate_database

__all__ = [
    "DatabaseReport",
    "DuplicateKeyError",
    "Glossary",
    "ImportStats",
    "Problem",
    "Term",
    "TranslationDatabase",
    "TranslationRow",
    "export_database",
    "import_rows",
    "load_rows",
    "make_id",
    "rows_to_records",
    "validate_database",
    "write_csv",
    "write_json",
    "write_jsonl",
]
