"""Console behaviour of the ops child processes, so the updater never opens visible windows on Windows.

The cause of the flashing windows: the updater runs under pythonw.exe, which has no console. CREATE_NO_WINDOW does not
give a GUI program one, so every console program beneath it (git, the test run) opened its own visible window.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lockkeeper import ops_common  # noqa: E402

WINDOWS = os.name == "nt"

# Runs inside the interpreter under test. Writes who shares whose console.
PROBE = textwrap.dedent(
    """
    import ctypes, json, os, subprocess, sys
    k = ctypes.windll.kernel32
    def console_pids():
        buf = (ctypes.c_uint * 64)()
        n = k.GetConsoleProcessList(buf, 64)
        return [buf[i] for i in range(n)]
    out = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2] == "leaf":
        json.dump({"pid": os.getpid(), "console": console_pids(), "window": int(k.GetConsoleWindow() or 0)}, open(out, "w"))
        raise SystemExit(0)
    sys.path.insert(0, sys.argv[2])
    from lockkeeper import ops_common
    mine = {"pid": os.getpid(), "console": console_pids()}
    child_py = ops_common.console_python(sys.executable)
    child_out = out + ".child"
    # Same call shape as the updater: a hidden-console python, then a plain grandchild beneath it.
    subprocess.run([child_py, "-c", "import subprocess,sys;subprocess.run([sys.executable,sys.argv[1],sys.argv[2],'leaf'])", __file__, child_out], creationflags=ops_common.NO_WINDOW, check=False)
    mine["child"] = json.load(open(child_out))
    mine["child_python"] = child_py
    json.dump(mine, open(out, "w"))
    """
)


class ConsolePythonTests(unittest.TestCase):
    def test_pythonw_is_replaced_by_python_exe_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "python.exe").write_text("")
            (Path(d) / "pythonw.exe").write_text("")
            self.assertEqual(ops_common.console_python(str(Path(d) / "pythonw.exe")), str(Path(d) / "python.exe"))
            self.assertEqual(ops_common.console_python(str(Path(d) / "PythonW.EXE")), str(Path(d) / "python.exe"))

    def test_other_interpreters_and_missing_sibling_are_left_alone(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "pythonw.exe").write_text("")
            self.assertEqual(ops_common.console_python(str(Path(d) / "pythonw.exe")), str(Path(d) / "pythonw.exe"))
        self.assertEqual(ops_common.console_python("/usr/bin/python3"), "/usr/bin/python3")

    def test_precheck_runs_everything_with_the_console_python(self) -> None:
        from unittest import mock

        from lockkeeper import updater

        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "python.exe").write_text("")
            (Path(d) / "pythonw.exe").write_text("")
            fake = str(Path(d) / "pythonw.exe")
            ok_git = subprocess.CompletedProcess([], 0, "", "")
            calls: list[str] = []

            def spy(argv, *a, **kw):  # noqa: ANN001
                calls.append(str(argv[0]))
                return subprocess.CompletedProcess(argv, 1, b"", b"")  # compile fails: stops after the first python call

            with mock.patch.object(updater, "git", return_value=ok_git), mock.patch.object(updater.subprocess, "run", spy):
                (Path(d) / "x").mkdir()
                with mock.patch.object(updater.tempfile, "mkdtemp", return_value=d):
                    # the worktree folder does not exist, so the compile step finds no sources: give it one
                    tree = Path(d) / "tree" / "scripts" / "lockkeeper"
                    tree.mkdir(parents=True)
                    (tree / "a.py").write_text("")
                    result = updater.precheck(Path(d), "HEAD", python=fake)
            self.assertEqual(result, (False, "the new version does not compile"))
            self.assertEqual(calls, [str(Path(d) / "python.exe")])


@unittest.skipUnless(WINDOWS, "Windows console behaviour")
class WindowsHiddenConsoleTests(unittest.TestCase):
    def _pythonw(self) -> str:
        w = Path(sys.executable).with_name("pythonw.exe")
        if not w.exists():
            self.skipTest("no pythonw.exe beside this interpreter")
        return str(w)

    def test_descendants_of_a_scheduled_pythonw_share_one_hidden_console(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            script = Path(d) / "probe.py"
            script.write_text(PROBE)
            out = Path(d) / "out.json"
            subprocess.run([self._pythonw(), str(script), str(out), str(Path(__file__).resolve().parents[1])], creationflags=ops_common.NO_WINDOW, timeout=60, check=False)
            got = json.loads(out.read_text())
            self.assertEqual(got["console"], [], "pythonw has no console: this is why children opened windows")
            self.assertTrue(got["child_python"].lower().endswith("python.exe"))
            child = got["child"]
            self.assertTrue(child["console"], "the grandchild has a console")
            self.assertEqual(child["window"], 0, "that console must be hidden")
            # The grandchild shares the console of its parent (the hidden one) instead of opening a new one: two processes at least.
            self.assertGreaterEqual(len(child["console"]), 2)


if __name__ == "__main__":
    unittest.main()
