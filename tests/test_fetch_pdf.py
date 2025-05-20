import aiohttp
import os

async def fetch_pdf(url: str, save_path: str):
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            # Check if the Content-Type is 'application/pdf'
            if response.status == 200 and 'application/pdf' in response.headers.get('Content-Type', ''):
                print(f"PDF found, saving to {save_path}")
                with open(save_path, 'wb') as f:
                    f.write(await response.read())
                print(f"Downloaded PDF to {save_path}")
            else:
                print(f"Failed to download PDF or content is not a PDF. Status: {response.status}")

# Example usage:
if __name__ == '__main__':
    url = 'https://arxiv.org/pdf/2205.11548'  # Replace with the URL you want to test
    save_path = '2205.11548.pdf'  # The file name to save the PDF as
    import asyncio
    asyncio.run(fetch_pdf(url, save_path))