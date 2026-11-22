import asyncio
import logging
import time

from .audio_storage import capture_enabled, expire_recordings
from .conversation_transcripts import process_next_job, maintain_transcripts


async def maintain(engine):
    last_cleanup = 0
    while True:
        try:
            if time.time()-last_cleanup >= 60:
                await asyncio.to_thread(expire_recordings, engine)
                await asyncio.to_thread(maintain_transcripts, engine)
                last_cleanup = time.time()
            if capture_enabled():
                await asyncio.to_thread(process_next_job, engine)
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.getLogger('ritmo.audio').warning('Audio maintenance cycle failed; retrying without payload logging.')
        await asyncio.sleep(2)
