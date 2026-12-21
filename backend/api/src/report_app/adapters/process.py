import os
import signal
import subprocess
import time

from ..core import Cancelled


def run_process(command, cwd, env, log, stop, progress):
    """Use a Windows kill-on-close job, or own process group on POSIX."""
    flags = 0
    if os.name == "nt":
        import win32con

        # Assign the launcher to the job before it can spawn its own interpreter.
        flags = subprocess.CREATE_NO_WINDOW | win32con.CREATE_SUSPENDED
    child = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=os.name != "nt",
        creationflags=flags,
    )
    job = None
    try:
        if os.name == "nt":
            import psutil
            import win32api
            import win32job

            job = win32job.CreateJobObject(None, "")
            kind = win32job.JobObjectExtendedLimitInformation
            limits = win32job.QueryInformationJobObject(job, kind)
            limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(job, kind, limits)
            process = win32api.OpenProcess(
                win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, child.pid
            )
            try:
                win32job.AssignProcessToJobObject(job, process)
            finally:
                process.Close()
            psutil.Process(child.pid).resume()
        while child.poll() is None:
            if stop.wait(0.5):
                raise Cancelled()
            progress()
        return child.returncode
    finally:
        if job:
            try:
                win32job.TerminateJobObject(job, 1)
                deadline = time.monotonic() + 15
                while win32job.QueryInformationJobObject(
                    job, win32job.JobObjectBasicAccountingInformation
                )["ActiveProcesses"]:
                    if time.monotonic() > deadline:
                        raise RuntimeError("Chưa xác nhận cây tiến trình đã thoát")
                    time.sleep(0.1)
            finally:
                job.Close()
        elif os.name != "nt":
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if child.poll() is None:
            child.kill()
        child.wait(timeout=15)
