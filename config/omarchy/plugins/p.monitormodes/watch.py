#!/usr/bin/env python3
"""Recover a usable internal display when an external connector disappears."""
import pathlib,subprocess,time
script=str(pathlib.Path(__file__).with_name('cycle.py'))
last_error=None
last_status=None
while True:
    try:
        result=subprocess.run(['/usr/bin/python3',script,'reconcile'],capture_output=True,text=True,timeout=30)
        error=result.stdout.strip() or result.stderr.strip() if result.returncode else None
        if error and error!=last_error: print(error,flush=True)
        status=result.stdout.strip()
        if not error and status and status!=last_status:
            print(status,flush=True)
            last_status=status
        last_error=error
    except (OSError,subprocess.TimeoutExpired) as exc:
        error=str(exc)
        if error!=last_error: print(error,flush=True)
        last_error=error
    time.sleep(1)
