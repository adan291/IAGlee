"""Tests unitarios para la migración y funciones de classifications con provider_id."""

import json
import sqlite3
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from app.cache import (
    _get_conn,
    get_classifications,
    init_db,
    migrate_classifications_provider,
    save_classifications,
)


@pytest.fixture
def temp_db(tmp_path: Path):
    """Crea una base de datos temporal para tests."""
    db_path = tmp_path / "test_cache.db"
    with patch("app.cache.DB_PATH", db_path):
        yield db_path


@pytest.fixture
def initialized_db(temp_db: Path):
    """Base de datos inicializada con todas las tablas y migraciones."""
    with patch("app.cache.DB_PATH", temp_db):
        init_db()
        yield temp_db


class TestMigrateClassificationsProvider:
    """Tests para migrate_classifications_provider()."""

    def test_adds_provider_id_column(self, temp_db: Path) -> None:
        """Verifica que se agrega la columna provider_id a classifications."""
        with patch("app.cache.DB_PATH", temp_db):
            # Crear tabla classifications sin provider_id
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE classifications (
                    email_id TEXT PRIMARY KEY,
                    classification_json TEXT NOT NULL,
                    classified_at REAL NOT NULL
                )
            """)
            conn.commit()
            conn.close()

            migrate_classifications_provider()

            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                cursor = conn.execute("PRAGMA table_info(classifications)")
                columns = {row["name"] for row in cursor.fetchall()}
                assert "provider_id" in columns
            finally:
                conn.close()

    def test_creates_index_on_provider_id(self, temp_db: Path) -> None:
        """Verifica que se crea el índice idx_classifications_provider."""
        with patch("app.cache.DB_PATH", temp_db):
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE classifications (
                    email_id TEXT PRIMARY KEY,
                    classification_json TEXT NOT NULL,
                    classified_at REAL NOT NULL
                )
            """)
            conn.commit()
            conn.close()

            migrate_classifications_provider()

            conn = sqlite3.connect(str(temp_db))
            try:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_classifications_provider'"
                )
                assert cursor.fetchone() is not None
            finally:
                conn.close()

    def test_existing_records_get_google_default(self, temp_db: Path) -> None:
        """Verifica que registros existentes reciben provider_id='google'."""
        with patch("app.cache.DB_PATH", temp_db):
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE classifications (
                    email_id TEXT PRIMARY KEY,
                    classification_json TEXT NOT NULL,
                    classified_at REAL NOT NULL
                )
            """)
            conn.execute(
                "INSERT INTO classifications (email_id, classification_json, classified_at) VALUES (?, ?, ?)",
                ("email_1", json.dumps({"category": "work"}), time.time()),
            )
            conn.commit()
            conn.close()

            migrate_classifications_provider()

            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT provider_id FROM classifications WHERE email_id = 'email_1'"
                ).fetchone()
                assert row["provider_id"] == "google"
            finally:
                conn.close()

    def test_idempotent_migration(self, temp_db: Path) -> None:
        """Verifica que ejecutar la migración múltiples veces no causa error."""
        with patch("app.cache.DB_PATH", temp_db):
            conn = sqlite3.connect(str(temp_db))
            conn.execute("""
                CREATE TABLE classifications (
                    email_id TEXT PRIMARY KEY,
                    classification_json TEXT NOT NULL,
                    classified_at REAL NOT NULL
                )
            """)
            conn.commit()
            conn.close()

            # Ejecutar dos veces sin error
            migrate_classifications_provider()
            migrate_classifications_provider()

    def test_init_db_calls_migration(self, temp_db: Path) -> None:
        """Verifica que init_db() ejecuta la migración de classifications."""
        with patch("app.cache.DB_PATH", temp_db):
            init_db()

            conn = sqlite3.connect(str(temp_db))
            conn.row_factory = sqlite3.Row
            try:
                cursor = conn.execute("PRAGMA table_info(classifications)")
                columns = {row["name"] for row in cursor.fetchall()}
                assert "provider_id" in columns
            finally:
                conn.close()


class TestSaveClassificationsWithProvider:
    """Tests para save_classifications() con provider_id."""

    def test_saves_with_default_google_provider(self, initialized_db: Path) -> None:
        """Verifica que sin provider_id explícito se usa 'google'."""
        with patch("app.cache.DB_PATH", initialized_db):
            save_classifications({"email_1": {"category": "work"}})

            conn = sqlite3.connect(str(initialized_db))
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT provider_id FROM classifications WHERE email_id = 'email_1'"
                ).fetchone()
                assert row["provider_id"] == "google"
            finally:
                conn.close()

    def test_saves_with_explicit_provider(self, initialized_db: Path) -> None:
        """Verifica que se guarda con el provider_id especificado."""
        with patch("app.cache.DB_PATH", initialized_db):
            save_classifications(
                {"email_ms_1": {"category": "personal"}},
                provider_id="microsoft",
            )

            conn = sqlite3.connect(str(initialized_db))
            conn.row_factory = sqlite3.Row
            try:
                row = conn.execute(
                    "SELECT provider_id FROM classifications WHERE email_id = 'email_ms_1'"
                ).fetchone()
                assert row["provider_id"] == "microsoft"
            finally:
                conn.close()

    def test_saves_multiple_classifications(self, initialized_db: Path) -> None:
        """Verifica que se guardan múltiples clasificaciones con el mismo provider."""
        with patch("app.cache.DB_PATH", initialized_db):
            classifications = {
                "email_1": {"category": "work"},
                "email_2": {"category": "personal"},
                "email_3": {"category": "spam"},
            }
            save_classifications(classifications, provider_id="microsoft")

            conn = sqlite3.connect(str(initialized_db))
            conn.row_factory = sqlite3.Row
            try:
                rows = conn.execute(
                    "SELECT email_id, provider_id FROM classifications"
                ).fetchall()
                assert len(rows) == 3
                for row in rows:
                    assert row["provider_id"] == "microsoft"
            finally:
                conn.close()


class TestGetClassificationsWithProvider:
    """Tests para get_classifications() con filtro de provider_id."""

    def test_returns_all_when_no_provider_filter(self, initialized_db: Path) -> None:
        """Verifica que sin filtro de provider retorna todas las clasificaciones."""
        with patch("app.cache.DB_PATH", initialized_db):
            save_classifications({"email_1": {"category": "work"}}, provider_id="google")
            save_classifications({"email_2": {"category": "personal"}}, provider_id="microsoft")

            result = get_classifications(["email_1", "email_2"])
            assert "email_1" in result
            assert "email_2" in result

    def test_filters_by_provider(self, initialized_db: Path) -> None:
        """Verifica que con filtro de provider solo retorna las de ese proveedor."""
        with patch("app.cache.DB_PATH", initialized_db):
            save_classifications({"email_1": {"category": "work"}}, provider_id="google")
            save_classifications({"email_2": {"category": "personal"}}, provider_id="microsoft")

            result = get_classifications(["email_1", "email_2"], provider_id="google")
            assert "email_1" in result
            assert "email_2" not in result

    def test_returns_empty_for_nonexistent_provider(self, initialized_db: Path) -> None:
        """Verifica que retorna vacío si no hay clasificaciones del proveedor."""
        with patch("app.cache.DB_PATH", initialized_db):
            save_classifications({"email_1": {"category": "work"}}, provider_id="google")

            result = get_classifications(["email_1"], provider_id="microsoft")
            assert result == {}

    def test_returns_empty_for_empty_ids(self, initialized_db: Path) -> None:
        """Verifica que retorna vacío para lista vacía de IDs."""
        with patch("app.cache.DB_PATH", initialized_db):
            result = get_classifications([], provider_id="google")
            assert result == {}

    def test_backward_compatible_without_provider(self, initialized_db: Path) -> None:
        """Verifica compatibilidad hacia atrás: funciona sin provider_id."""
        with patch("app.cache.DB_PATH", initialized_db):
            save_classifications({"email_1": {"category": "work"}})
            result = get_classifications(["email_1"])
            assert "email_1" in result
            assert result["email_1"] == {"category": "work"}
