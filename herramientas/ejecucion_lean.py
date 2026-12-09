"""Ejecuta Lean en un grupo propio para que el vencimiento alcance también a sus hijos."""

import os
import signal
import subprocess


def ejecutar(comando, *, cwd, input, timeout):
    with subprocess.Popen(
        comando,
        cwd=cwd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as proceso:
        try:
            salida, errores = proceso.communicate(input, timeout=timeout)
        except BaseException:
            try:
                os.killpg(proceso.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proceso.communicate()
            raise
        return subprocess.CompletedProcess(comando, proceso.returncode, salida, errores)
