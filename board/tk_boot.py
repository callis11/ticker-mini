# Ticker Mini - the safety net for updates.
#
# After an update installs, the file upd_trial counts the starts. Once the new version has run for two minutes
# it calls confirm() and the count goes away. If instead it fails to start three times in a row, the old files
# (kept in prev/) are put back, that version is remembered in upd_skip so it is never installed again, and the
# ticker restarts on the version that worked.
import os
import time

TRIAL = "upd_trial"


def _count():
    try:
        with open(TRIAL) as f:
            return int(f.read())
    except (OSError, ValueError):
        return -1


def _write(name, text):
    with open(name, "w") as f:
        f.write(text)


def _exists(p):
    try:
        os.stat(p)
        return True
    except OSError:
        return False


def restore():
    """Put the files from before the update back."""
    try:
        names = os.listdir("prev")
    except OSError:
        names = []
    for n in names:
        if n == "_new":                          # files the update added: take them away again
            with open("prev/_new") as f:
                for x in f.read().split():
                    try:
                        os.remove(x)
                    except OSError:
                        pass
            os.remove("prev/_new")
            continue
        try:
            os.remove(n)
        except OSError:
            pass
        os.rename("prev/" + n, n)
    try:
        with open("upd_version") as f:
            _write("upd_skip", f.read())         # never try this version again
    except OSError:
        pass
    for x in (TRIAL, "upd_version"):
        try:
            os.remove(x)
        except OSError:
            pass


def confirm():
    """The new version runs fine: forget the old files."""
    if not _exists(TRIAL):
        return
    try:
        for n in os.listdir("prev"):
            os.remove("prev/" + n)
    except OSError:
        pass
    for x in (TRIAL, "upd_version"):
        try:
            os.remove(x)
        except OSError:
            pass


def start():
    n = _count()
    if n >= 3:
        print("update would not start 3 times: putting the old version back")
        restore()
        import machine
        machine.reset()
    elif n >= 0:
        _write(TRIAL, str(n + 1))
    try:
        import main
        import asyncio
        asyncio.run(main.App().run())
    except KeyboardInterrupt:                    # Thonny's Stop button: leave the board at its prompt
        raise
    except Exception as e:
        print("could not start:", repr(e))
        if n >= 0:                               # a new version that crashes: restart and count it
            time.sleep(3)
            import machine
            machine.reset()
        raise
