"""build_model.py の検証（外部へは接続しない）。 python3 -m unittest discover -s tests"""
import contextlib, io, json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build_model as bm

PAGE = ('<a href="ChokaDetail/1">2026年08月02日 シイラ船 シイラ 60cm ～ 128cm '
        'ヒット 214 回 キャッチ 188 本 10 名 船長コメント 5 名で好調</a>'
        '<a href="ChokaDetail/2">2026年08月01日 タチウオ船 30 本 8 名</a>')
OLD = '<a href="ChokaDetail/3">2020年01月01日 シイラ船 シイラ キャッチ 9 本 3 名</a>'


def quiet(fn, *a):
    with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
        return fn(*a), err.getvalue()


class BuildModelTest(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.object(bm.time, "sleep"), mock.patch.object(bm, "LISTAPI", "https://example.invalid/secret-path")):
            p.start(); self.addCleanup(p.stop)

    def test_parse_only_target_boat(self):
        self.assertEqual(bm.parse_page(PAGE), [
            {"date": "2026-08-02", "size_max": 128, "caught": 188, "hits": 214, "anglers": 10}])

    def test_scrape_stops_at_cutoff_and_clips(self):
        with mock.patch.object(bm, "fetch_list", side_effect=[PAGE, OLD]):
            self.assertEqual([r["date"] for r in bm.scrape("2024-12-22")], ["2026-08-02"])

    def test_temporary_failure_is_retried(self):
        with mock.patch.object(bm, "fetch_list", side_effect=[OSError("x"), PAGE, OLD]):
            recs, _ = quiet(bm.scrape, "2024-12-22")
        self.assertEqual(len(recs), 1)

    def test_partial_scrape_keeps_existing_model(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd(); os.chdir(d); self.addCleanup(os.chdir, cwd)
            with open("model.json", "w") as f:
                f.write('{"keep": true}')
            pages = [PAGE] + [OSError("https://example.invalid/secret-path")] * 3
            with mock.patch.object(bm, "fetch_list", side_effect=pages), \
                    contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as c:
                    bm.main()
            self.assertEqual(c.exception.code, 1)
            with open("model.json") as f:
                self.assertEqual(json.load(f), {"keep": True})
            self.assertNotIn("secret-path", err.getvalue())   # 公開ログに取得元を出さない
            os.chdir(cwd)

    def test_two_years_ago_leap_day(self):
        self.assertEqual(bm.two_years_ago(bm.datetime.date(2028, 2, 29)).isoformat(), "2026-02-28")


if __name__ == "__main__":
    unittest.main()
