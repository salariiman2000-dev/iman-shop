"""ایندکس GIN با pg_trgm برای جستجوی فازی نام محصولات (فقط PostgreSQL)."""
import logging

from django.db import migrations, models

logger = logging.getLogger("iman.migrations")


def create_indexes(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        # افزودنه pg_trgm (در صورت نبود دسترسی، جستجو به حالت icontains بازمی‌گردد)
        try:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        except Exception as err:
            logger.warning("ایجاد افزونه pg_trgm ممکن نشد (%s)؛ جستجو در حالت جایگزین کار می‌کند.", err)
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS products_search_text_trgm "
            "ON products_product USING gin (search_text gin_trgm_ops)"
        )
        cursor.execute("DROP INDEX IF EXISTS products_name_trgm")
        cursor.execute("DROP INDEX IF EXISTS products_short_desc_trgm")


def drop_indexes(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP INDEX IF EXISTS products_search_text_trgm")


class Migration(migrations.Migration):
    dependencies = [("products", "0002_pg_trgm_index")]
    operations = [
        migrations.AddField(
            model_name="product",
            name="search_text",
            field=models.CharField(
                blank=True, db_index=True, editable=False, max_length=600,
                verbose_name="متن جستجو (خودکار)",
            ),
        ),
        migrations.RunPython(create_indexes, drop_indexes),
    ]
