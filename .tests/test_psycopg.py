"""SQL loading, parameter conversion, and identifier composition regressions."""

import unittest

from pathlib import Path
from tempfile import TemporaryDirectory

from psycopg import sql

from sofia_utils.psycopg import load_sql_script


class LoadSQLScriptTests (unittest.TestCase) :

    def setUp(self) -> None :
        
        load_sql_script.cache_clear()

    def test_plain_sql_remains_a_string_and_preserves_braces(self) -> None :
        
        source = "SELECT @value, '{\"key\": 1}'::jsonb, 'no@mail.com';"
        query = load_sql_script(sql_text = source)
        self.assertIsInstance( query, str)
        self.assertEqual(
            query, "SELECT %(value)s, '{\"key\": 1}'::jsonb, 'no@mail.com';",
        )

    def test_identifiers_and_values_use_separate_placeholders(self) -> None :
        
        query = load_sql_script(
            sql_text = "UPDATE {table} SET {column} = @value WHERE {column} = @old_value;",
            table    = ( "public", "MixedCase" ),
            column   = "select",
        )
        self.assertIsInstance( query, sql.Composed)
        self.assertEqual(
            query.as_string(),
            'UPDATE "public"."MixedCase" SET "select" = %(value)s '
            'WHERE "select" = %(old_value)s;',
        )

    def test_quotes_and_sql_syntax_remain_inside_identifiers(self) -> None :
        
        query = load_sql_script(
            sql_text = "SELECT {column} FROM {table}",
            column   = 'x"; DROP TABLE accounts; -- @value',
            table    = ( 'schema"name', "table.with.dot" ),
        )
        self.assertEqual(
            query.as_string(),
            'SELECT "x""; DROP TABLE accounts; -- @value" '
            'FROM "schema""name"."table.with.dot"',
        )

    def test_literal_braces_can_be_escaped_when_composing(self) -> None :
        
        query = load_sql_script(
            sql_text = "SELECT {column}, '{{\"key\": 1}}'::jsonb",
            column   = "value",
        )
        self.assertEqual( query.as_string(), 'SELECT "value", \'{"key": 1}\'::jsonb')

    def test_file_loading_supports_identifiers_and_cache(self) -> None :
        
        with TemporaryDirectory(dir = Path(__file__).parent) as directory :
            path = Path(directory) / "query.sql"
            path.write_text("SELECT @value FROM {table}", encoding = "utf-8")
            query = load_sql_script( path, table = ( "public", "first" ))
            self.assertIs( query, load_sql_script( path, table = ( "public", "first" )))
            self.assertEqual( load_sql_script.cache_info().hits, 1)
            other = load_sql_script( path, table = ( "public", "second" ))
            self.assertEqual( other.as_string(), 'SELECT %(value)s FROM "public"."second"')
            self.assertEqual( load_sql_script(str(path)), "SELECT %(value)s FROM {table}")

    def test_empty_sql_and_exclusive_inputs(self) -> None :
        
        self.assertEqual( load_sql_script(sql_text = ""), "")
        for kwargs in [
            {},
            { "filepath" : "file.sql", "sql_text" : "" },
            { "filepath" : "", "sql_text" : "SELECT 1" },
            { "filepath" : "", "sql_text" : "" },
        ] :
            with self.subTest(kwargs = kwargs) :
                with self.assertRaises(ValueError) :
                    load_sql_script(**(kwargs))

    def test_missing_template_identifier_fails(self) -> None :
        
        with self.assertRaises(KeyError) :
            load_sql_script( sql_text = "SELECT {column} FROM {table}", column = "value")


if __name__ == "__main__" :
    unittest.main()
