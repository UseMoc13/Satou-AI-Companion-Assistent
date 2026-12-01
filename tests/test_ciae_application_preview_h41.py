import unittest
from urllib.parse import urlsplit, parse_qs

from satou.tools.ciae_application_preview_h41 import (
    AppCandidate, BrowserPlan, app_candidate, resolve_app, url_for, preview_browser,
)


class ApplicationTests(unittest.TestCase):
    def test_exact_alias_and_unique_identity(self):
        row=app_candidate("firefox.exe",r"C:\Program Files\Mozilla Firefox\firefox.exe","hklm_app_paths")
        self.assertEqual(resolve_app("Mozilla Firefox",(row,)),("candidate",row))
        self.assertEqual(resolve_app("Discord",(row,)),("missing",None))
        other=app_candidate("firefox",r"D:\Apps\firefox.exe","hkcu_app_paths")
        self.assertEqual(resolve_app("Firefox",(row,other)),("ambiguous",None))

    def test_reject_non_executable_or_untrusted_path_syntax(self):
        for path in (r"\\server\share\firefox.exe",r"C:\Apps\..\firefox.exe",
                     r"C:\Apps\firefox.exe:stream",r"C:\Apps\firefox.exe --flag",
                     r"C:\Apps\other.exe",r"%TEMP%\firefox.exe",
                     r"firefox.exe"):
            with self.subTest(path=path),self.assertRaises(ValueError):
                app_candidate("firefox",path,"hklm_app_paths")
        with self.assertRaises(ValueError):
            resolve_app("Firefox",(AppCandidate("firefox","bad","hkcu_app_paths"),))


class BrowserTests(unittest.TestCase):
    def test_requested_language_variants(self):
        for text,browser in (("Buka Firefox, cari YouTube","firefox"),
                             ("Buka YouTube di Firefox","firefox"),
                             ("Buka yotube di browser","default"),
                             ("Buka beranda YouTube-ku","default"),
                             ("Tolong bukain YouTube lewat Firefox","firefox")):
            with self.subTest(text=text):
                plan=preview_browser(text)
                self.assertEqual(plan,BrowserPlan(browser,"youtube"))
                self.assertEqual(url_for(plan),"https://www.youtube.com/")

    def test_search_query_is_encoded_not_executed(self):
        plan=preview_browser("Cari tutorial Python & Laravel di YouTube di Firefox")
        self.assertEqual(plan,BrowserPlan("firefox","youtube","tutorial Python & Laravel"))
        parts=urlsplit(url_for(plan))
        self.assertEqual(parts.scheme,"https")
        self.assertEqual(parts.netloc,"www.youtube.com")
        self.assertEqual(parse_qs(parts.query),{"search_query":["tutorial Python & Laravel"]})
        self.assertEqual(url_for(BrowserPlan("default","google","hello world")),
                         "https://www.google.com/search?q=hello+world")

    def test_unknown_negation_and_conditions_abstain(self):
        for text in ("Jangan buka YouTube","Buka YouTube jika login",
                     "Buka YouTube lalu kirim pesan","Buka itu",
                     "Buka https://example.com","Buka YouTube di browser asing"):
            self.assertIsNone(preview_browser(text))

    def test_no_arbitrary_destination(self):
        for plan in (BrowserPlan("firefox","file:///secret"),
                     BrowserPlan("cmd.exe","youtube"),
                     BrowserPlan("default","youtube","hello\nworld")):
            with self.assertRaises(ValueError):
                url_for(plan)


if __name__ == "__main__":
    unittest.main()
