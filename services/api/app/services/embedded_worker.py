import asyncio
import os
import shlex
import sys
from pathlib import Path

from app.core.config import get_settings


class EmbeddedWorkerManager:
    def __init__(self) -> None:
        self._process: asyncio.subprocess.Process | None = None
        self._stopping = False

    async def start(self) -> None:
        settings = get_settings()
        if not settings.run_worker_in_api:
            return
        if self._process and self._process.returncode is None:
            return
        self._stopping = False

        await self._launch()
        asyncio.create_task(self._monitor())

    async def stop(self) -> None:
        self._stopping = True
        if not self._process or self._process.returncode is not None:
            return
        self._process.terminate()
        try:
            await asyncio.wait_for(self._process.wait(), timeout=10)
        except asyncio.TimeoutError:
            self._process.kill()
            await self._process.wait()

    async def _launch(self) -> None:
        settings = get_settings()
        worker_dir = self._resolve_worker_dir()
        command = shlex.split(settings.worker_command)
        if command and command[0] == "python":
            command[0] = sys.executable

        env = os.environ.copy()
        env["PYTHONPATH"] = str(worker_dir)

        self._process = await asyncio.create_subprocess_exec(
            *command,
            cwd=worker_dir,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )

    async def _pipe_logs(self) -> None:
        if not self._process or not self._process.stdout:
            return
        while True:
            line = await self._process.stdout.readline()
            if not line:
                break
            print(f"[embedded-worker] {line.decode(errors='replace').rstrip()}", flush=True)

    async def _monitor(self) -> None:
        while not self._stopping:
            process = self._process
            if not process:
                return
            await self._pipe_logs()
            code = await process.wait()
            if self._stopping:
                return
            print(f"[embedded-worker] exited with status {code}; restarting in 5 seconds", flush=True)
            await asyncio.sleep(5)
            await self._launch()

    def _resolve_worker_dir(self) -> Path:
        services_dir = Path(__file__).resolve().parents[3]
        worker_dir = services_dir / "worker"
        if not worker_dir.exists():
            raise RuntimeError(f"Worker directory not found: {worker_dir}")
        return worker_dir


embedded_worker = EmbeddedWorkerManager()
