import unittest, sqlite3, tempfile, os
from database import (connect, money, status, totals, suggest, suggest_plan, substitutes, alt_name, add_flower, parse_months, month_names, in_season, CATALOG)


def names(plan):
    return [p['name'] for p in plan]


class Tests(unittest.TestCase):
    def setUp(self):
        self.c = connect(':memory:')

    def tearDown(self):
        self.c.close()

    def fid(self, name):
        return self.c.execute('SELECT id FROM flowers WHERE common_name=?', (name,)).fetchone()[0]

    # --- money / status ---
    def test_money(self):
        self.assertEqual(money('12.34'), 1234)

    def test_invalid(self):
        for v in ['', '-1', 'NaN', '1.234', 'abc', '1000000.01']:
            with self.assertRaises(ValueError):
                money(v)

    def test_status(self):
        self.assertEqual(status(80, 40, 70), 'Above baseline')
        self.assertEqual(status(30, 40, 70), 'Below baseline')
        self.assertEqual(status(50, 40, 70), 'Within baseline')

    # --- catalog content ---
    def test_catalog_loaded_with_details(self):
        self.assertEqual(self.c.execute('SELECT count(*) FROM flowers').fetchone()[0], len(CATALOG))
        self.assertGreaterEqual(len(CATALOG), 15)
        missing = self.c.execute("SELECT count(*) FROM flowers WHERE description IS NULL OR care IS NULL OR color IS NULL").fetchone()[0]
        self.assertEqual(missing, 0)

    # --- suggestion rules ---
    def test_budget_never_exceeded(self):
        for occasion in ['Gift', 'Wedding', 'Memorial', 'Other']:
            for b in [0, 100, 500, 3000, 10000, 50000, 500000]:
                for m in [1, 6, 11]:
                    spent = sum(p['qty'] * p['price'] for p in suggest_plan(self.c, b, occasion, m))
                    self.assertLessEqual(spent, b)

    def test_suggest_too_low(self):
        self.assertEqual(suggest(self.c, 500, 'Gift'), [])

    def test_plan_has_all_roles_with_budget(self):
        roles = [p['role'] for p in suggest_plan(self.c, 50000, 'Gift', 6)]
        self.assertEqual(roles, ['Focal', 'Filler', 'Greenery'])

    def test_overpriced_flower_not_chosen(self):
        # Rose (PHP 80) is above its baseline, so a fairly priced focal flower should win
        self.assertNotIn('Rose', names(suggest_plan(self.c, 50000, 'Gift', 6)))

    def test_memorial_prefers_white_in_season(self):
        chosen = names(suggest_plan(self.c, 20000, 'Memorial', 11))
        self.assertIn('Gladiolus', chosen)
        self.assertIn('Chrysanthemum', chosen)

    def test_unavailable_flower_never_suggested(self):
        self.c.execute("UPDATE flowers SET availability='Unavailable' WHERE common_name='Chrysanthemum'")
        self.assertNotIn('Chrysanthemum', names(suggest_plan(self.c, 20000, 'Memorial', 11)))

    def test_stem_cap(self):
        for p in suggest_plan(self.c, 5000000, 'Gift', 6):
            self.assertLessEqual(p['qty'], 12)

    # --- CRUD on lists ---
    def test_crud(self):
        c = self.c
        i = c.execute("INSERT INTO saved_shopping_lists(title,occasion,target_budget) VALUES('Test','Gift',10000)").lastrowid
        c.execute('INSERT INTO bouquet_items(list_id,flower_id,quantity,actual_cost) VALUES(?,?,?,?)', (i, 1, 2, 12000))
        self.assertEqual(totals(c, i), (16000, 12000))
        c.execute('UPDATE bouquet_items SET quantity=1 WHERE list_id=?', (i,))
        self.assertEqual(totals(c, i), (8000, 12000))
        c.execute('DELETE FROM saved_shopping_lists WHERE id=?', (i,))
        self.assertEqual(totals(c, i), (0, 0))

    def test_duplicate(self):
        self.c.execute("INSERT INTO saved_shopping_lists(title) VALUES('Test')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute("INSERT INTO saved_shopping_lists(title) VALUES('Test')")

    # --- months / seasons ---
    def test_parse_months(self):
        self.assertEqual(parse_months('12, 2,2'), '2,12')
        for bad in ['', 'abc', '0', '13', '1,,2']:
            with self.assertRaises(ValueError):
                parse_months(bad)

    def test_month_names_and_season(self):
        self.assertEqual(month_names('2,12'), 'Feb, Dec')
        self.assertEqual(month_names(','.join(str(m) for m in range(1, 13))), 'Year-round')
        self.assertTrue(in_season('2,12', 12))
        self.assertFalse(in_season('2,12', 6))

    # --- adding flowers ---
    def test_add_flower(self):
        add_flower(self.c, ' Peony ', 'Focal', '30', '60', '45.50', '6,7', 'Pink', 'Lush bloom', '')
        r = self.c.execute("SELECT common_name,current_price,peak_months,description,care FROM flowers WHERE common_name='Peony'").fetchone()
        self.assertEqual(r, ('Peony', 4550, '6,7', 'Lush bloom', 'No care notes yet.'))

    def test_add_flower_rejects_bad_input(self):
        bad = [('', 'Focal', '30', '60', '45', '6'),            # empty name
               ('rose', 'Focal', '30', '60', '45', '6'),        # duplicate (any case)
               ('Peony', 'Other', '30', '60', '45', '6'),       # bad role
               ('Peony', 'Focal', '60', '30', '45', '6'),       # min > max
               ('Peony', 'Focal', '30', '60', '0', '6'),        # zero price
               ('Peony', 'Focal', '30', '60', '45', '14')]      # bad month
        for args in bad:
            with self.assertRaises(ValueError):
                add_flower(self.c, *args)

    # --- substitutes ---
    def test_substitutes_matched_look_first(self):
        subs = substitutes(self.c, self.fid('Rose'))
        self.assertEqual([s[3] for s in subs[:2]], ['Matched look', 'Matched look'])
        self.assertEqual({s[0] for s in subs[:2]}, {'Carnation', 'Lisianthus'})
        self.assertTrue(all(s[3] == 'Same role' for s in subs[2:]))

    def test_substitutes_are_two_way(self):
        self.assertIn('Rose', [s[0] for s in substitutes(self.c, self.fid('Carnation'))])

    def test_unavailable_substitute_hidden(self):
        self.c.execute("UPDATE flowers SET availability='Unavailable' WHERE common_name='Carnation'")
        self.assertNotIn('Carnation', [s[0] for s in substitutes(self.c, self.fid('Rose'))])

    def test_alt_name(self):
        self.assertIn(alt_name(self.c, self.fid('Rose')), ['Carnation', 'Lisianthus'])
        self.assertEqual(alt_name(self.c, self.fid('Eucalyptus')), 'Leatherleaf fern')

    def test_alt_name_skips_overpriced(self):
        # Rose is above baseline, so it must not be offered as the alternative to Carnation
        self.assertNotIn(alt_name(self.c, self.fid('Carnation')), ['Rose', ''])


class UpgradeTests(unittest.TestCase):
    """An old (version 1) dangwise.db must upgrade without losing the user's data."""

    def make_old_db(self, path):
        o = sqlite3.connect(path)
        o.executescript('''CREATE TABLE flowers(id INTEGER PRIMARY KEY, common_name TEXT UNIQUE NOT NULL, role TEXT, baseline_min_price INTEGER, baseline_max_price INTEGER, current_price INTEGER, availability TEXT, peak_months TEXT, care TEXT);
        CREATE TABLE saved_shopping_lists(id INTEGER PRIMARY KEY, title TEXT UNIQUE, occasion TEXT, target_budget INTEGER);
        CREATE TABLE bouquet_items(id INTEGER PRIMARY KEY, list_id INTEGER REFERENCES saved_shopping_lists(id) ON DELETE CASCADE, flower_id INTEGER REFERENCES flowers(id), quantity INTEGER CHECK(quantity>0), actual_cost INTEGER, UNIQUE(list_id,flower_id));
        INSERT INTO flowers VALUES(1,'Rose','Focal',4000,7000,9999,'Available','2,12','old care');
        INSERT INTO saved_shopping_lists VALUES(1,'My list','Gift',50000);
        INSERT INTO bouquet_items VALUES(1,1,1,5,NULL);''')
        o.commit()
        o.close()

    def test_upgrade_keeps_user_data(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'old.db')
            self.make_old_db(path)
            c = connect(path)
            price, desc = c.execute("SELECT current_price,description FROM flowers WHERE common_name='Rose'").fetchone()
            self.assertEqual(price, 9999)                      # user's price kept
            self.assertIsNotNone(desc)                         # new info added
            self.assertEqual(c.execute('SELECT count(*) FROM flowers').fetchone()[0], len(CATALOG))
            self.assertEqual(c.execute('SELECT count(*) FROM bouquet_items').fetchone()[0], 1)  # list kept
            c.close()

    def test_deleted_flower_stays_deleted(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'x.db')
            c = connect(path)
            c.execute("DELETE FROM flowers WHERE common_name='Tulip'")
            c.commit()
            c.close()
            c = connect(path)
            self.assertIsNone(c.execute("SELECT 1 FROM flowers WHERE common_name='Tulip'").fetchone())
            c.close()


if __name__ == '__main__':
    unittest.main()
