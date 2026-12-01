#!/usr/bin/env python3
"""Make cSurvey start faster on this computer: NGen (KORAK 0, optional).

cSurvey's ~20 s start-up is .NET compiling its own code (and DevExpress's, 67
DLLs) on every launch - CPU-bound, the same with or without a survey, no
network (measured 2026-12-01). `ngen install cSurveyPC.exe` compiles it and
every DLL it loads into the machine's native-image cache once; the start-up
then took ~10 s, all 44 assemblies loading as native images. The rest is
cSurvey's own start-up work.

NGen needs administrator rights: `install` asks for them through Windows' UAC
prompt, runs ngen.exe there and prints its log. A newer cSurvey (KORAK 0's
copy refreshed from the Drive) falls back to the old speed until this runs
again; `check` says so. Undo: `ngen.exe uninstall <path to cSurveyPC.exe>`.

Usage:
  python csurvey_ngen.py install   # UAC prompt, then several minutes
  python csurvey_ngen.py check     # done / not done / stale - never writes

Stdlib only - the kit runs on operators' machines.
"""

import argparse
import ctypes
import json
import os
import subprocess
import sys
import time

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import csurvey_driver  # noqa: E402

EXE = "cSurveyPC.exe"
# Beside the exe, like csurvey_local's stamp: the cSurveyPC.exe this computer's
# native images were made from (size + mtime).
STAMP = ".csurvey-ngen.json"
LOG = "csurvey-ngen.log"
ERROR_CANCELLED = 1223            # the user said "No" to the UAC prompt


def ngen_exe():
    windir = os.environ.get("WINDIR") or r"C:\Windows"
    return os.path.join(windir, "Microsoft.NET", "Framework64", "v4.0.30319", "ngen.exe")


def target(override=None):
    """The cSurveyPC.exe the dashboard opens (same order as csurvey_driver)."""
    return os.path.join(csurvey_driver.find_csurvey_dir(override), EXE)


def exe_stamp(exe):
    st = os.stat(exe)
    return {"exe_size": st.st_size, "exe_mtime": int(st.st_mtime)}


def _stamp_path(exe):
    return os.path.join(os.path.dirname(exe), STAMP)


def read_stamp(exe):
    try:
        with open(_stamp_path(exe), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def registered(exe, runner=subprocess.run):
    """Is `exe` an NGen root on this computer? (`ngen display` needs no admin.)"""
    try:
        out = runner([ngen_exe(), "display", "cSurveyPC", "/nologo"],
                     capture_output=True, text=True, timeout=60).stdout or ""
    except (OSError, subprocess.SubprocessError):
        return False
    return os.path.normcase(os.path.abspath(exe)) in [
        os.path.normcase(line.strip()) for line in out.splitlines()]


def state(exe, runner=subprocess.run):
    """'nema-csurveya' | 'ne' (not done) | 'zastarjelo' (older cSurvey) | 'da'."""
    if not os.path.isfile(exe):
        return "nema-csurveya"
    if not registered(exe, runner):
        return "ne"
    stamp = read_stamp(exe)
    if stamp is not None and stamp != exe_stamp(exe):
        return "zastarjelo"
    return "da"


def _run_elevated(exe, log):
    """ngen install through UAC; -> (exit code, None) or (None, why)."""
    from ctypes import wintypes

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong),
                    ("hwnd", wintypes.HWND), ("lpVerb", wintypes.LPCWSTR),
                    ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                    ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int),
                    ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
                    ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
                    ("dwHotKey", wintypes.DWORD), ("hIcon", wintypes.HANDLE),
                    ("hProcess", wintypes.HANDLE)]

    # cmd /c "<whole line>": with more than two quotes cmd drops only the
    # first and the last, so the line is wrapped in one more pair.
    line = '""%s" install "%s" /nologo > "%s" 2>&1"' % (ngen_exe(), exe, log)
    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040                       # SEE_MASK_NOCLOSEPROCESS
    info.lpVerb = "runas"
    info.lpFile = os.path.join(os.environ.get("WINDIR") or r"C:\Windows", "System32", "cmd.exe")
    info.lpParameters = "/c " + line
    info.nShow = 7                                # SW_SHOWMINNOACTIVE
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        err = ctypes.GetLastError()
        if err == ERROR_CANCELLED:
            return None, "odbijeno u Windows prozoru za administratorska prava"
        return None, "Windows nije pokrenuo ngen (greska %d)" % err
    kernel32 = ctypes.windll.kernel32
    kernel32.WaitForSingleObject(info.hProcess, 0xFFFFFFFF)
    code = wintypes.DWORD()
    kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
    kernel32.CloseHandle(info.hProcess)
    return code.value, None


def cmd_check(exe, out=sys.stdout):
    s = state(exe)
    print({
        "nema-csurveya": "cSurvey nije pronaden: %s" % exe,
        "ne": "cSurvey na ovom racunalu nije ubrzan (NGen) – gumb 'Ubrzaj pokretanje cSurveya'",
        "zastarjelo": "cSurvey je zamijenjen novijim – ubrzanje (NGen) ponovi",
        "da": "cSurvey je ubrzan (NGen): %s" % exe,
    }[s], file=out)
    return 0


def cmd_install(exe, out=sys.stdout, elevate=_run_elevated):
    if os.name != "nt":
        print("NGen postoji samo na Windowsima.", file=out)
        return 1
    if not os.path.isfile(exe):
        print("cSurvey nije pronaden: %s – prvo 'Kopiraj cSurvey na ovo racunalo'." % exe, file=out)
        return 1
    if not os.path.isfile(ngen_exe()):
        print("Nema ngen.exe (.NET Framework 4): %s" % ngen_exe(), file=out)
        return 1
    log = os.path.join(os.path.dirname(os.path.dirname(exe)), LOG)
    print("Ubrzavam cSurvey: %s" % exe, file=out)
    print("Windows ce pitati za administratorska prava – potvrdi. Zatim pricekaj "
          "nekoliko minuta (racunalo ce raditi punom snagom).", file=out)
    out.flush()
    started = time.monotonic()
    code, why = elevate(exe, log)
    if why:
        print("Nije napravljeno: %s." % why, file=out)
        return 1
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            lines = [line.rstrip() for line in f if line.strip()]
    except OSError:
        lines = []
    # "Failed to load dependency X of assembly Y" is ngen skipping a DLL that
    # cSurvey never loads at start-up (binding redirects it does not ship with:
    # 5 of them on the dev laptop, 2026-12-01). Harmless, so only counted.
    skipped = [line for line in lines if line.startswith("Failed to load dependency")]
    for line in [line for line in lines if line not in skipped][-15:]:
        print("  " + line, file=out)
    if skipped:
        print("  (%d pomocnih DLL-ova ngen preskace – bezopasno; zapis: %s)" % (len(skipped), log), file=out)
    minutes = (time.monotonic() - started) / 60.0
    if code != 0:
        print("ngen je zavrsio s greskom (izlazni kod %s) nakon %.1f min; cijeli zapis: %s"
              % (code, minutes, log), file=out)
        return 1
    try:
        with open(_stamp_path(exe), "w", encoding="utf-8") as f:
            json.dump(exe_stamp(exe), f)
    except OSError:
        pass                                     # only `check` reads it
    print("Gotovo za %.1f min. cSurvey se sada pokrece oko dvostruko brze." % minutes, file=out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["install", "check"])
    ap.add_argument("--csurvey-dir", help="cSurvey folder (default: as csurvey_driver finds it)")
    a = ap.parse_args(argv)
    exe = target(a.csurvey_dir)
    return cmd_install(exe) if a.command == "install" else cmd_check(exe)


if __name__ == "__main__":
    sys.exit(main())
