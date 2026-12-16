"""Voice in/out using Windows' built-in speech (System.Speech via PowerShell).

No extra downloads, audio stays on the PC. Hindi + English dictation follows
the Windows speech language the user has installed.
"""
from __future__ import annotations

import subprocess
import sys

_LISTEN = r"""
Add-Type -AssemblyName System.Speech
$rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine
$rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$rec.SetInputToDefaultAudioDevice()
try {
  $r = $rec.Recognize([TimeSpan]::FromSeconds(12))
  if ($r) { [Console]::Out.Write($r.Text) }
} finally { $rec.Dispose() }
"""

_SPEAK = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.Speak([Console]::In.ReadToEnd())
"""


def listen() -> str:
    if sys.platform != "win32":
        raise RuntimeError("Voice input needs Windows speech recognition.")
    out = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _LISTEN],
        capture_output=True, text=True, timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = out.stdout.strip()
    if not text:
        raise RuntimeError("Kuch sunai nahi diya — mic check karo, phir bolo.")
    return text


def speak(text: str):
    if sys.platform != "win32" or not text:
        return
    subprocess.Popen(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _SPEAK],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ).communicate(text.encode(), timeout=30)
