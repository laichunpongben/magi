import asyncio

import aiofiles.os

async def check():
    path = 'data/2311.107231.pdf'
    if await aiofiles.os.path.exists(path):
        return True
    return False

if __name__ == "__main__":
    print(asyncio.run(check()))
