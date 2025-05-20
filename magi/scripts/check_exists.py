import asyncio

import aiofiles.os

async def check():
    path = 'data/2311.107231.pdf'
    if await aiofiles.os.path.exists(path):
        return True
    return False

print(asyncio.run(check()))