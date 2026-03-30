from pathlib import Path
from typing import Union

import aiofiles.os


async def path_exists(path: Union[Path, str]) -> bool:
    return await aiofiles.os.path.exists(str(path))