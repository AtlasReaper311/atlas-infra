import pathlib
import re
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "lockkeeper" / "windows" / "fire-routine-test.ps1"


class RoutineTestScript(unittest.TestCase):
    def setUp(self):
        self.text = SCRIPT.read_text(encoding="utf-8")

    def test_sends_exactly_one_fixed_request(self):
        self.assertEqual(len(re.findall(r"Invoke-RestMethod", self.text)), 1)
        self.assertIn("""-Body '{"text":"test 1"}'""", self.text)
        code = "\n".join(line for line in self.text.splitlines() if not line.lstrip().startswith("#"))
        self.assertNotRegex(code, r"\b(while|for|foreach|Start-Sleep)\b")

    def test_marker_is_written_before_sending_and_checked_first(self):
        self.assertLess(self.text.index("Test-Path $Marker"), self.text.index("Read-Host"))
        self.assertLess(self.text.index("Set-Content -Path $Marker"), self.text.index("Invoke-RestMethod"))

    def test_token_is_hidden_encrypted_and_never_printed(self):
        self.assertIn("-AsSecureString", self.text)
        code = "\n".join(line for line in self.text.splitlines() if not line.lstrip().startswith("#"))
        for saver in ("ConvertFrom-SecureString", "Set-Content -Path $Token", "Out-File", "Add-Content", "[Environment]::SetEnvironmentVariable"):
            self.assertNotIn(saver, code)
        for line in self.text.splitlines():
            if re.search(r"Write-Host|Write-Output|Out-File|Add-Content", line):
                self.assertNotIn("$token", line)
                self.assertNotIn("$headers", line)

    def test_only_the_anthropic_fire_address_is_accepted(self):
        self.assertIn(r"^https://api\.anthropic\.com/v1/claude_code/routines/trig_", self.text)


if __name__ == "__main__":
    unittest.main()
