import glob
import os
import re
import string
import unittest

from port_medium import i18n
from tests.helpers import ROOT


class Catalog(unittest.TestCase):
    def test_every_used_key_exists(self):
        used = set()
        for f in glob.glob(os.path.join(ROOT, "port_medium/*.py")):
            src = open(f).read()
            used |= set(re.findall(r'\b_\("([a-z_0-9]+)"', src))
            used |= set(re.findall(r'"((?:hint|dr)_[a-z_]+)"', src))
        used |= {"alias_format", "alias_taken", "maybe_held_by", "all_silent_hint_reset"}
        used = {k for k in used if not k.endswith("_")}       # prefixes like "alias_" + reason
        self.assertEqual(sorted(used - set(i18n.MSG)), [])

    def test_both_languages_take_the_same_fields(self):
        f = string.Formatter()
        for k, (en, tr) in i18n.MSG.items():
            fields = lambda s: {x[1] for x in f.parse(s) if x[1]}  # noqa: E731
            self.assertEqual(fields(en), fields(tr), k)

    def test_detect(self):
        self.assertEqual(i18n.detect({"LANG": "tr_TR.UTF-8"}), "tr")
        self.assertEqual(i18n.detect({"PM_LANG": "en", "LANG": "tr_TR.UTF-8"}), "en")
        self.assertEqual(i18n.detect({}), "en")
