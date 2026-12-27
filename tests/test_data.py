import sqlite3
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import generate as g


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.path = Path(folder.name)/'sample.db'
        g.build(cls.path)

    def setUp(self):
        self.c = sqlite3.connect(self.path)
        self.addCleanup(self.c.close)

    def test_repeatable(self):
        copy = self.path.with_name('copy.db')
        g.build(copy)
        self.assertEqual(self.path.read_bytes(),copy.read_bytes())

    def test_integrity(self):
        for query in [
            'DELETE FROM supply_usage WHERE rowid=2',
            'UPDATE monthly_operations SET location_id=99 WHERE rowid=1',
            'UPDATE supply_usage SET cases_supported=0 WHERE rowid=3',
            "UPDATE source_mapping SET raw_code='unknown' WHERE rowid=1",
            'DELETE FROM budget_periods WHERE rowid=1',
        ]:
            with self.subTest(query=query):
                self.c.execute(query)
                with self.assertRaises(ValueError):
                    g.validate(self.c)
                self.c.rollback()

    def test_constraints(self):
        for query in ['INSERT INTO monthly_operations SELECT * FROM monthly_operations LIMIT 1',
                      'UPDATE supply_usage SET units_used=-1','UPDATE monthly_operations SET labor_expense=-1',
                      'INSERT INTO locations VALUES (5,\'North Campus\')']:
            with self.assertRaises(sqlite3.IntegrityError):
                self.c.execute(query)

    def test_filtered_join(self):
        where=" WHERE period >= '2026-10' AND location_id=1 AND service_line_id=1"
        def sums(table,fields):
            return self.c.execute(f'SELECT {fields} FROM {table}'+where).fetchone()
        totals='count(*),sum(patient_volume),sum(net_revenue),sum(budget_expense)'
        self.assertEqual(sums('facts',totals),sums('monthly_operations',totals))
        self.assertAlmostEqual(sums('facts','sum(supply_expense)')[0],
                               sums('supply_usage','sum(units_used*unit_cost)')[0],delta=.01)
        self.assertEqual(sums('facts','count(*)')[0],24)

    def test_events(self):
        self.assertEqual(self.c.execute("SELECT count(*) FROM quality WHERE status='WARN'").fetchone()[0],1)
        prices=self.c.execute("""SELECT unit_cost FROM supply_usage WHERE supply_category_id=1
                             AND period IN ('2026-09','2026-10') GROUP BY period ORDER BY period""").fetchall()
        self.assertAlmostEqual(prices[1][0]/prices[0][0],1.65)
