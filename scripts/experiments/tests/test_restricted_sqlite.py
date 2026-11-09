import sqlite3
import unittest
from scripts.experiments.restricted_sqlite import query

class ReadOnlyQueryTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.db.execute('create table items (name text, amount integer)')
        self.db.executemany('insert into items values (?,?)',[('a',3),('b',5)])
    def tearDown(self): self.db.close()
    def test_aggregate_and_row_limit(self):
        self.assertEqual(query(self.db,'select sum(amount) as n from items')['rows'],[[8]])
        self.assertTrue(query(self.db,'select * from items',max_rows=1)['truncated'])
    def test_unknown_quoted_identifier_is_error(self):
        with self.assertRaises(sqlite3.OperationalError): query(self.db,'select "missing_column" from items')
    def test_rejects_mutation_and_external_access(self):
        for statement in ["delete from items", "attach database '/tmp/no.db' as evil", "pragma database_list", "select load_extension('bad')"]:
            with self.subTest(statement=statement):
                with self.assertRaises(sqlite3.DatabaseError): query(self.db,statement)
        self.assertEqual(self.db.execute('select count(*) from items').fetchone()[0],2)

if __name__=='__main__': unittest.main()
