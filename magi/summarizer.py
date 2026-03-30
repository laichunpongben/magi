import os
import re
import aiohttp
import asyncio

from bs4 import BeautifulSoup
from sqlalchemy import create_engine, Column, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.future import select

from llm_agents import setup_agent
from models import VerifiedReference
from config import POSTGRES_CONNECTION
from utils.http_helper import get_random_user_agent
from utils.logging_helper import logger

DATA_FOLDER = './data'

# Create an async engine for PostgreSQL
engine = create_async_engine(POSTGRES_CONNECTION, echo=False)

# Create an async sessionmaker
SessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Function to extract the Arxiv paper ID from the filename
def extract_arxiv_paper_id(filename: str):
    match = re.match(r'(\d{4}\.\d{4,5})(?:v\d+)?\.pdf', filename)
    if match:
        return match.group(1)
    return None

# Function to extract the SSRN paper ID from the filename
def extract_ssrn_paper_id(filename: str):
    match = re.match(r'ssrn-(\d+)\.pdf', filename)
    if match:
        return match.group(1)
    return None

# Function to fetch the required info from the Arxiv abstract page using aiohttp
async def fetch_info_from_arxiv(paper_id: str, http_session: aiohttp.ClientSession):
    url = f'https://arxiv.org/abs/{paper_id}'
    headers = {
        'User-Agent': get_random_user_agent(),  # Set random user-agent
    }
    async with http_session.get(url, headers=headers) as response:
        if response.status != 200:
            raise Exception(f"Failed to fetch abstract page for {paper_id}")
        html = await response.text()
        soup = BeautifulSoup(html, 'html.parser')

        # Extract DOI
        doi_tag = soup.find('a', {'id': 'arxiv-doi-link'})
        doi = doi_tag['href'] if doi_tag else None

        # Extract Title
        title_tag = soup.find('h1', {'class': 'title mathjax'})
        title = title_tag.get_text(strip=True).replace("Title:", "") if title_tag else None

        # Extract Authors
        authors_tag = soup.find('div', {'class': 'authors'})
        authors = ', '.join([author.get_text(strip=True) for author in authors_tag.find_all('a')]) if authors_tag else None

        # Extract Year
        year_tag = soup.find('div', {'class': 'dateline'})
        year = re.search(r'\d{4}', year_tag.get_text()) if year_tag else None
        year = year.group() if year else None

        # Extract Citation
        citation_tag = soup.find('span', {'class': 'arxivid'})
        citation = citation_tag.get_text(strip=True) if citation_tag else None

        # Extract Abstract
        abstract_block = soup.find('blockquote', {'class': 'abstract mathjax'})
        abstract = abstract_block.get_text(strip=True).replace("Abstract:", "") if abstract_block else None

        return title, authors, year, citation, abstract, doi

# Function to fetch the required info from the SSRN abstract page using aiohttp
async def fetch_info_from_ssrn(paper_id: str, http_session: aiohttp.ClientSession):
    url = f'https://papers.ssrn.com/sol3/papers.cfm?abstract_id={paper_id}'
    headers = {
        'User-Agent': get_random_user_agent(),  # Set random user-agent
    }
    async with http_session.get(url, headers=headers) as response:
        if response.status != 200:
            raise Exception(f"Failed to fetch abstract page for SSRN paper {paper_id}")
        html = await response.text()
        soup = BeautifulSoup(html, 'html.parser')

        # Extract Title - Look for the first <h1> tag inside <div class="box-container box-abstract-main">
        title_tag = soup.find('div', class_='box-container box-abstract-main').find('h1') if soup.find('div', class_='box-container box-abstract-main') else None
        title = title_tag.get_text(strip=True) if title_tag else None

        # Extract Authors - Look for <a> elements with title="View other papers by this author"
        authors_tag = soup.find_all('a', {'title': 'View other papers by this author'})
        authors = ', '.join([author.get_text(strip=True) for author in authors_tag if not author.find('span')]) if authors_tag else None

        # Extract Citation, DOI, and Year from the suggested citation
        citation_block = soup.find('div', {'id': 'selectable', 'class': 'suggested-citation'})
        citation = None
        doi = None
        year = None
        if citation_block:
            citation_text = citation_block.get_text(strip=True)
            citation = citation_text.split('Available at SSRN:')[0].strip() if citation_text else None

            # Extract DOI link (if exists)
            doi_tag = citation_block.find('a', class_='textlink')
            doi = doi_tag['href'] if doi_tag else None

            # Extract Year from the citation text (only independent 4 digits)
            year_match = re.search(r'(?<!\d)(\d{4})(?!\d)', citation_text)
            if year_match:
                year = year_match.group(1)

        # Extract Abstract
        abstract_block = soup.find('div', {'class': 'abstract-text'})
        if abstract_block:
            # Remove any <h3> tags inside the abstract block
            for h3_tag in abstract_block.find_all('h3'):
                h3_tag.decompose()  # Removes the <h3> tag and its content

            abstract = abstract_block.get_text(strip=True) if abstract_block else None
        else:
            abstract = None

        return title, authors, year, citation, abstract, doi

# Function to summarize the abstract using an agent
async def summarize_abstract(abstract: str, agent):
    prompt = f"Summarize the abstract in one sentence: {abstract}"
    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = await agent.arun(prompt)
            return response.content.strip()
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 1s, 2s, 4s
                logger.warning(f"LLM call failed (attempt {attempt + 1}/{max_retries}): {e}. Retrying in {wait_time}s...")
                await asyncio.sleep(wait_time)
            else:
                logger.error(f"LLM call failed after {max_retries} attempts: {e}")
                raise

# Async function to process PDFs
async def summarize_pdfs():
    folder_path = DATA_FOLDER
    agent = setup_agent()  # Create agent once and reuse for all PDFs

    async with aiohttp.ClientSession() as http_session:  # Reuse HTTP session
        async with SessionLocal() as session:  # Use async session
            # Loop through files in the folder
            for filename in os.listdir(folder_path):
                if filename.endswith(".pdf"):
                    arxiv_id = extract_arxiv_paper_id(filename)
                    ssrn_id = extract_ssrn_paper_id(filename)

                    if arxiv_id:
                        repository = "arxiv"
                        paper_id = arxiv_id
                    elif ssrn_id:
                        repository = "ssrn"
                        paper_id = ssrn_id
                    else:
                        logger.debug(f"Unknown paper type for file: {filename}")
                        continue

                    try:
                        # Check if the paper_id already exists in the database
                        existing_reference = await session.execute(
                            select(VerifiedReference).filter_by(id=paper_id)
                        )
                        existing_reference = existing_reference.scalars().first()

                        if existing_reference:
                            # Skip processing if paper_id exists in the DB
                            logger.debug(f"Paper {paper_id} already exists in the database. Skipping.")
                            continue

                        logger.info(f"Processing paper {paper_id} from {repository}...")

                        # Fetch the required info asynchronously
                        if repository == "arxiv":
                            title, authors, year, citation, abstract, doi = await fetch_info_from_arxiv(paper_id, http_session)
                        elif repository == "ssrn":
                            title, authors, year, citation, abstract, doi = await fetch_info_from_ssrn(paper_id, http_session)

                        logger.info(f"TITLE: {title}")
                        logger.info(f"AUTHORS: {authors}")
                        logger.info(f"YEAR: {year}")
                        logger.info(f"CITATION: {citation}")
                        logger.info(f"ABSTRACT: {abstract}")
                        logger.info(f"DOI: {doi}")

                        # Summarize the abstract asynchronously
                        summary = await summarize_abstract(abstract, agent)
                        logger.info(f"SUMMARY: {summary}")

                        # Store the result in the database asynchronously
                        new_summary = VerifiedReference(
                            id=paper_id,
                            repository=repository,
                            doi=doi,
                            title=title,
                            authors=authors,
                            year=int(year) if year else None,
                            citation=citation,
                            abstract=abstract,
                            summary=summary,
                        )
                        session.add(new_summary)

                        # Commit the session asynchronously
                        await session.commit()

                        logger.info(f"Processed {filename} and stored summary.")

                        if repository == "ssrn":
                            await asyncio.sleep(5)
                        else:
                            await asyncio.sleep(0.25)

                    except Exception as e:
                        logger.error(f"Error processing {filename}: {e}")

# Running the script asynchronously
if __name__ == "__main__":
    asyncio.run(summarize_pdfs())
