"""The SSH desktop stays private and preserves existing dashboard layouts."""
from pathlib import Path
import runpy
import sqlite3
import unittest

HERE = Path(__file__).resolve().parent
SCHEMA = runpy.run_path(str(HERE.parents[1] / 'staging/test_sync_homarr.py'))['SCHEMA']
SQL = (HERE / 'reconcile-codex.sql').read_text()


class CodexTileTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.db.executescript(SCHEMA + '''
          INSERT INTO board(id,name,is_public) VALUES('admin-board','Admin',0);
          INSERT INTO section(id,board_id) VALUES('admin-section','admin-board');
          INSERT INTO layout(id,board_id) VALUES('admin-layout','admin-board');
        ''')

    def tearDown(self):
        self.db.close()

    def test_repeat_preserves_user_position_and_unrelated_items(self):
        self.db.executescript(SQL)
        self.db.execute("UPDATE item_layout SET x_offset=3 WHERE item_id='dhlcodexdesktopitem001'")
        self.db.commit()
        self.db.executescript(SQL)
        self.assertEqual(self.db.execute('SELECT x_offset FROM item_layout').fetchall(), [(3,)])
        self.assertEqual(self.db.execute("SELECT id FROM item WHERE board_id='main'").fetchall(), [('existing',)])
        self.assertEqual(self.db.execute("SELECT json_extract(options,'$.json.pingEnabled') FROM item WHERE id='dhlcodexdesktopitem001'").fetchone(), (0,))
        self.assertEqual(self.db.execute('PRAGMA foreign_key_check').fetchall(), [])

    def test_public_board_is_refused_before_any_app_write(self):
        self.db.execute("UPDATE board SET is_public=1 WHERE name='Admin'")
        self.db.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.executescript(SQL)
        self.db.rollback()
        self.assertIsNone(self.db.execute("SELECT id FROM app WHERE id='dhlcodexdesktopapp0001'").fetchone())


if __name__ == '__main__':
    unittest.main()
