import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "winlock", Path(__file__).parents[1] / "main.pyw"
)
winlock = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(winlock)


class ProcessScanningTests(TestCase):
    def test_running_targets_are_deduplicated_and_case_insensitive(self):
        processes = [
            SimpleNamespace(info={"name": "chrome.exe"}),
            SimpleNamespace(info={"name": "CHROME.EXE"}),
            SimpleNamespace(info={"name": "unprotected.exe"}),
            SimpleNamespace(info={"name": None}),
        ]

        with patch.object(winlock.psutil, "process_iter", return_value=processes):
            self.assertEqual(winlock.get_running_targets(), {"chrome.exe"})

    def test_any_process_named_handles_missing_names(self):
        processes = [
            SimpleNamespace(info={"name": None}),
            SimpleNamespace(info={"name": "Brave.exe"}),
        ]

        with patch.object(winlock.psutil, "process_iter", return_value=processes):
            self.assertTrue(winlock.any_process_named("brave.exe"))
            self.assertFalse(winlock.any_process_named("opera.exe"))

    def test_custom_target_such_as_zen_is_detected_once(self):
        processes = [
            SimpleNamespace(info={"name": "zen.exe"}),
            SimpleNamespace(info={"name": "ZEN.EXE"}),
        ]

        with (
            patch.object(winlock, "TARGET_APPS", [*winlock.TARGET_APPS, "zen.exe"]),
            patch.object(winlock.psutil, "process_iter", return_value=processes),
        ):
            self.assertEqual(winlock.get_running_targets(), {"zen.exe"})
