"""The examples that projects copy have to be right, nobody checks them again there."""
import json
import shutil
import subprocess
import unittest

from pathlib import Path


REPO = Path(__file__).resolve().parent.parent / "skills/seniorhand/project"


@unittest.skipUnless(shutil.which("node"), "needs node")
class CutPrivate(unittest.TestCase):
    def cut(self, text, **what):
        code = f'import {{ cutPrivate }} from {json.dumps(str(REPO / "families/service/examples/cut-private.mjs"))}; console.log(JSON.stringify(cutPrivate(...{json.dumps([text, what])})))'
        done = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_what_went_to_the_service_is_gone_in_every_spelling(self):
        for text, what, wanted in (
            ("Beneficiary Meera Iyer (XX44BANK0099887766): account closed", {"values": ["XX44BANK0099887766"], "names": ["Meera Iyer"]}, "Beneficiary *** (***): account closed"),
            ("XX44 BANK 0099 8877 66 is closed", {"values": ["XX44BANK0099887766"]}, "*** is closed"),
            ('Street "HILL ROAD 12 PUNE" not found for Ms IYER', {"values": ["Hill Road 12, Pune"], "names": ["Meera Iyer"]}, 'Street "***" not found for Ms ***'),
            # The message holds the name. The longest has to go first, or the rest of the message stays
            ('Too long: "Dear Omar, your surgery is on Monday"', {"values": ["Dear Omar, your surgery is on Monday"], "names": ["Omar Khan"]}, 'Too long: "***"'),
            ("नाम मीरा अय्यर नहीं मिला", {"names": ["मीरा अय्यर"]}, "नाम *** नहीं मिला"),
            ("मीरा को पत्र नहीं मिला", {"names": ["मीरा अय्यर"]}, "*** को पत्र नहीं मिला"),
        ):
            self.assertEqual(self.cut(text, **what), wanted)

    def test_what_nobody_named_is_gone_as_well(self):
        self.assertEqual(self.cut("Account XX44BANK0099887766 is closed"), "Account *** is closed")
        self.assertEqual(self.cut("mail to meera@example.org came back, call 9876543210"), "mail to *** came back, call ***")

    def test_the_reason_stays(self):
        for text, what in (
            ("Error 503: daily limit reached", {"values": [40, "", None], "names": [None, " "]}),
            # Part of a word is no match
            ("Iyerson Ltd is closed", {"names": ["Meera Iyer"]}),
            ("a.b (c) [d] $1 $& \\1", {"values": ["x$&"]}),
        ):
            self.assertEqual(self.cut(text, **what), text)
        self.assertEqual(self.cut(None), "")
        self.assertEqual(self.cut("no (such) thing", values=["a(b", "["]), "no (such) thing")
