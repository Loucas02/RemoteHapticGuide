"""Real-vest output through the official bHaptics SDK.

The SDK is async, while the vest window runs a Tkinter loop. The SDK
therefore gets its own asyncio loop in a background thread, and every call
returns a concurrent.futures.Future that the window polls without blocking.
"""

import asyncio
import os
import threading
from pathlib import Path

from config import HAPTIC_EVENTS

INIT_TIMEOUT = 15.0


class BhapticsOutput:

    def __init__(self):
        from dotenv import load_dotenv

        load_dotenv(Path(__file__).parent / ".env")

        self.app_id = os.getenv("BHAPTICS_APP_ID")
        self.api_key = os.getenv("BHAPTICS_API_KEY")

        if not self.app_id or not self.api_key:
            raise SystemExit(
                "bHaptics output needs BHAPTICS_APP_ID and "
                "BHAPTICS_API_KEY in .env"
            )

        # Imported here so the virtual vest works without the SDK installed.
        import bhaptics_python

        self.sdk = bhaptics_python
        self.healthy = None

        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(
            target=self.loop.run_forever, daemon=True
        )
        self.thread.start()

    def _submit(self, coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop)

    def start(self):
        """Initializes the SDK; blocks until done. Exits on failure."""
        try:
            initialized = self._submit(
                self._initialize()
            ).result(INIT_TIMEOUT)
        except Exception as error:
            raise SystemExit(f"bHaptics SDK initialization error: {error}")

        if not initialized:
            raise SystemExit(
                "bHaptics SDK initialization failed "
                "(is bHaptics Player running?)"
            )

        self.healthy = True

    # SDK calls must be made inside self.loop: the SDK looks up the running
    # event loop when it is called, not when it is awaited.
    async def _initialize(self):
        return await self.sdk.registry_and_initialize(
            self.app_id, self.api_key, ""
        )

    async def _close(self):
        await self.sdk.stop_all()
        await self.sdk.close()

    async def _play(self, command):
        try:
            await self.sdk.stop_all()
            request_id = await self.sdk.play_event(HAPTIC_EVENTS[command])
        except Exception as error:
            print(f"SDK ERROR: {error}", flush=True)
            self.healthy = False
            return "SDK_ERROR"

        if request_id == -1:
            self.healthy = False
            return "SDK_ERROR"

        self.healthy = True
        return "REQUESTED"

    async def _stop(self):
        try:
            await self.sdk.stop_all()
        except Exception as error:
            print(f"SDK ERROR: {error}", flush=True)
            self.healthy = False
            return "SDK_ERROR"
        return "REQUESTED"

    def play(self, command):
        """Stops the current pattern and plays the event for command.
        The future resolves to "REQUESTED" or "SDK_ERROR"."""
        return self._submit(self._play(command))

    def stop(self):
        return self._submit(self._stop())

    def close(self):
        try:
            self._submit(self._close()).result(4.0)
        except Exception:
            pass
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)

    def describe(self):
        if self.healthy is None:
            return "starting"
        return "ok" if self.healthy else "ERROR"
