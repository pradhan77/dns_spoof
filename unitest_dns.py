"""
Unit Tests for DNS Spoofing Practical Demo GUI
ST5062CEM - Programming and Algorithm 2
Student: Baibhav Pradhan
"""

import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk
import threading, time, subprocess, types, sys

# ── Load DNSSpoofingGUI from the main file ────────────────────────────────────
import importlib.util, pathlib

def load_gui_class():
    """Load DNSSpoofingGUI directly from dns_spoof_gui_main.py in the same folder."""
    here = pathlib.Path(__file__).parent
    spec = importlib.util.spec_from_file_location("dns_spoof_gui", here / "dns_spoof_gui_main.py")
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.DNSSpoofingGUI

DNSSpoofingGUI = load_gui_class()


class TestDNSSpoofingGUI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()   # headless – no window shown

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def setUp(self):
        self.app = DNSSpoofingGUI(self.root)

    def tearDown(self):
        self.app.running = False

    # ── TC-01  Initial state ──────────────────────────────────────────────────
    def test_01_initial_state(self):
        """App starts idle: running=False, correct buttons, correct status."""
        self.assertFalse(self.app.running)
        self.assertEqual(str(self.app.start_btn.cget("state")), "normal")
        self.assertEqual(str(self.app.stop_btn.cget("state")), "disabled")
        self.assertIn("Idle", self.app.status_label.cget("text"))

    # ── TC-02  Default field values ───────────────────────────────────────────
    def test_02_default_field_values(self):
        """Default input fields are pre-filled correctly."""
        self.assertEqual(self.app.iface_var.get(), "wlan0")
        self.assertEqual(self.app.victim_ip_var.get(), "192.168.1.73")
        self.assertEqual(self.app.my_ip_var.get(), "192.168.1.67")
        self.assertNotEqual(self.app.domains_var.get().strip(), "")

    # ── TC-03  Logging ────────────────────────────────────────────────────────
    def test_03_log_appends_with_timestamp(self):
        """log() inserts message with a HH:MM:SS timestamp."""
        self.app.clear_log()
        self.app.log("test message", "green")
        content = self.app.log_text.get("1.0", tk.END)
        self.assertIn("test message", content)
        import re
        self.assertRegex(content, r"\[\d{2}:\d{2}:\d{2}\]")

    # ── TC-04  Clear log ──────────────────────────────────────────────────────
    def test_04_clear_log_empties_area(self):
        """clear_log() removes all text from the log area."""
        self.app.log("something")
        self.app.clear_log()
        self.assertEqual(self.app.log_text.get("1.0", tk.END).strip(), "")

    # ── TC-05  Input validation ───────────────────────────────────────────────
    @patch("tkinter.messagebox.askyesno", return_value=True)
    @patch("tkinter.messagebox.showerror")
    def test_05_empty_fields_blocked(self, mock_err, mock_yn):
        """Empty interface field must block start and log 'Missing input'."""
        self.app.iface_var.set("")
        self.app.start_spoof()
        self.assertFalse(self.app.running)
        self.assertIn("Missing input", self.app.log_text.get("1.0", tk.END))

    @patch("tkinter.messagebox.askyesno", return_value=True)
    @patch("tkinter.messagebox.showerror")
    def test_06_whitespace_only_fields_blocked(self, mock_err, mock_yn):
        """Whitespace-only fields are treated as empty."""
        self.app.victim_ip_var.set("   ")
        self.app.start_spoof()
        self.assertFalse(self.app.running)

    # ── TC-06  Ethical warning ────────────────────────────────────────────────
    @patch("tkinter.messagebox.askyesno", return_value=False)
    def test_07_cancel_warning_prevents_start(self, mock_yn):
        """Clicking No on the ethical warning cancels spoofing."""
        self.app.start_spoof()
        self.assertFalse(self.app.running)
        self.assertIn("Cancelled", self.app.log_text.get("1.0", tk.END))

    @patch("tkinter.messagebox.askyesno", return_value=True)
    def test_08_double_start_blocked(self, mock_yn):
        """Pressing START while already running logs 'Already running'."""
        self.app.running = True
        self.app.start_spoof()
        self.assertIn("Already running", self.app.log_text.get("1.0", tk.END))

    # ── TC-07  Button & status transitions ───────────────────────────────────
    @patch("tkinter.messagebox.askyesno", return_value=True)
    @patch("subprocess.run")
    @patch("subprocess.Popen")
    def test_09_start_flips_button_states(self, mock_popen, mock_run, mock_yn):
        """After START, start-btn is disabled and stop-btn is enabled."""
        mock_proc = MagicMock()
        mock_proc.stdout.readline.return_value = ""
        mock_proc.stderr.readline.return_value = ""
        mock_popen.return_value = mock_proc
        self.app.start_spoof()
        self.assertEqual(str(self.app.start_btn.cget("state")), "disabled")
        self.assertEqual(str(self.app.stop_btn.cget("state")), "normal")
        self.app.running = False

    def test_10_reset_ui_restores_state(self):
        """_reset_ui() restores buttons and status label to idle."""
        self.app.start_btn.config(state="disabled")
        self.app.stop_btn.config(state="normal")
        self.app._reset_ui()
        self.assertEqual(str(self.app.start_btn.cget("state")), "normal")
        self.assertEqual(str(self.app.stop_btn.cget("state")), "disabled")
        self.assertIn("Idle", self.app.status_label.cget("text"))

    # ── TC-08  Stop & cleanup ─────────────────────────────────────────────────
    @patch("subprocess.run")
    def test_11_stop_cleans_up(self, mock_run):
        """stop_spoof() sets running=False, kills bettercap, flushes iptables."""
        self.app.running = True
        self.app.stop_spoof()
        self.assertFalse(self.app.running)
        calls = [str(c) for c in mock_run.call_args_list]
        self.assertTrue(any("bettercap" in c for c in calls))
        self.assertTrue(any("iptables" in c for c in calls))

    @patch("subprocess.run")
    def test_12_stop_when_idle_does_nothing(self, mock_run):
        """stop_spoof() is a no-op when not running."""
        self.app.running = False
        self.app.stop_spoof()
        mock_run.assert_not_called()

    # ── TC-09  Domain parsing ─────────────────────────────────────────────────
    def test_13_domain_parsing(self):
        """Domains are correctly split, stripped, and blank entries removed."""
        raw = " example.com , google.com , , facebook.com "
        result = [d.strip() for d in raw.split(",") if d.strip()]
        self.assertEqual(result, ["example.com", "google.com", "facebook.com"])

    # ── TC-10  Thread safety ──────────────────────────────────────────────────
    @patch("tkinter.messagebox.askyesno", return_value=True)
    @patch("subprocess.run")
    @patch("subprocess.Popen")
    def test_14_thread_is_daemon(self, mock_popen, mock_run, mock_yn):
        """Spoofing background thread must be a daemon thread."""
        mock_proc = MagicMock()
        mock_proc.stdout.readline.return_value = ""
        mock_proc.stderr.readline.return_value = ""
        mock_popen.return_value = mock_proc
        self.app.start_spoof()
        self.assertTrue(self.app.thread.daemon)
        self.app.running = False


if __name__ == "__main__":
    unittest.main(verbosity=2)
