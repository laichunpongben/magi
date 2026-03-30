# retriever.py

import os
import asyncio
import json
import random
from typing import Optional
import logging

from pydantic import ValidationError

# Disable SQLAlchemy logging
sqlalchemy_logger = logging.getLogger('sqlalchemy.engine.Engine')
sqlalchemy_logger.disabled = True

from dotenv import load_dotenv
from pydantic import BaseModel
from phi.agent import RunResponse

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.future import select
from sqlalchemy.dialects.postgresql import insert

from models import Reference, VerifiedReference
from response_models import ReferenceList
from llm_agents import (
    setup_search_agent,
    setup_structured_output_agent,
)
from utils.logging_helper import logger
from config import POSTGRES_CONNECTION, OPENAI_API_KEY

# Create an async engine
engine = create_async_engine(POSTGRES_CONNECTION, echo=True)

# Use AsyncSession instead of Session
SessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,  # Use AsyncSession for async queries
    expire_on_commit=False,
)

# Define function to ask questions via the combined agent and return structured output
async def rag(prompt: str, api_key: Optional[str] = None, response_format: Optional[BaseModel] = None):
    search_agent = setup_search_agent(api_key=api_key, num_documents=20)  # approx 20480 tokens
    output_agent = setup_structured_output_agent(api_key=api_key, response_format=response_format)

    # Get the response from the combined agent
    search_response: RunResponse = await search_agent.arun(
        f"{prompt}. Only give you results based on the findings from the knowledge base, but do not include any external knowledge."
    )
    logger.info(search_response.content)

    structured_response: RunResponse = await output_agent.arun(f"{prompt}. You may use your knowledge online and combine with the following context to produce the desired results. You should convert the information into the format of the fields according to the descriptions, fill out missing information, verify, refine, correct and override existing info to your best knowledge and with your best efforts. Do not fabricate false information. CONTEXT: {search_response.content}.")

    logger.info(structured_response.content)

    try:
        response_json = json.loads(structured_response.content)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse LLM response as JSON: {e}")
        return None

    try:
        validated = response_format.model_validate(response_json)
        return validated.model_dump()
    except ValidationError as e:
        logger.error(f"LLM response failed Pydantic validation: {e}")
        return None

# Function to generate the prompt dynamically
def prompt_get_references(subject: str, num_references: int):
    return f"""To your best efforts, as many as it should fit the following requirements, 
    list out up to {num_references} papers on the {subject} from the paper's abstract section or literature review section or references section, 
    from the papers found in the knowledge base, or otherwise found online or known in the pre-training, 
in descending order of their impact (better results mean better), popularity (more mentions mean better), and recency (newer means better). 
The necessary info includes title, authors, year, and citation. Url is optional. 
Typically in a reference, it follows the order: authors, title, then citation. Citation should not preceed authors or title. 
Do not fabricate authors or citation if you do not find it, rather leave it blank. 
Always prefer papers that are published at Arxiv or SSRN over other publishers, and they should come first. 
ScienceDirect or ResearchGate or OpenReview or MDPI or ieeexplore or Springer should come next. 
If a paper is already fully indexed in the knowledge base, skip it and find another paper. 
Exclude papers without clear, specific, and verifiable citation. 
Exclude papers that are older than year 2000. 
If the citation provides sufficient clues, you may guess the url from it. 
Always prefer a link that directly accesses and downloads the pdf file. e.g. https://arxiv.org/pdf/2405.14616 , https://arxiv.org/pdf/2301.03113 
For Arxiv url, it should have prefix https://arxiv.org/pdf/ follow by an ID with optional version suffix. It never ends with .pdf extension. Remove the extension from arxiv. 
If you have no info on optional fields, simply exclude them from the return. 
The results should follow this format strictly:
    - Title: [paper title] (max length: 100 chars)
    - Author(s): [author names, should exist for paper older than a few months] (max length: 100 chars)
    - Year: [publishing year] (max length: 4 chars)
    - Citation: [how to find and cite the paper, such as 'arXiv preprint arXiv:1507.06527', should be a unique identifier for one paper] (max length: 100 chars)
    - URL: [url to the paper] (max length: 100 chars)
Ensure the info in each item are matched within itself, i.e. the Citation should point to the paper of the correct title. Info of different items should never mix up. 
An example reference can look like: Kulkarni, T. D.; Saeedi, A.; Gautam, S.; and Gershman, S. J. 2016b. Deep successor reinforcement learning. arXiv preprint arXiv:1606.02396. 
Avoid looking up a textbook as reference. Only academic papers, whitepapers or techinical reports are wanted. 
Your response should never exceed 127000 tokens (approximately 508000 char length)."""

# Function to fetch references (or other types of information) based on a dynamically generated prompt
async def get_references(subject: str, num_references: int, api_key: Optional[str] = None):
    prompt = prompt_get_references(subject, num_references)
    response_format = ReferenceList
    return await rag(prompt, api_key=api_key, response_format=response_format)

# Save new references into the PostgreSQL database
async def save_references(references):
    """Save the updated list of references into the database, avoiding duplicates and updating status."""
    async with SessionLocal() as session:
        for ref in references:
            # Prepare the query to check if a reference with the same title, authors, year, citation, and url exists
            stmt = insert(Reference).values(
                title=ref['title'],
                authors=ref['authors'],
                year=ref['year'],
                citation=ref['citation'],
                url=ref['url'],
                status=ref.get('status', None),  # Default to None if status is not provided
                verified=ref.get('verified', None),
                downloaded=ref.get('downloaded', None),
                indexed=ref.get('indexed', None),
            )
            # Use the 'on conflict' clause to update the status if there's a conflict based on all fields
            stmt = stmt.on_conflict_do_update(
                index_elements=['title', 'authors', 'year', 'citation', 'url'],
                set_=dict(
                    status=ref.get('status', None), 
                    verified=ref.get('verified', None),
                    downloaded=ref.get('downloaded', None),
                    indexed=ref.get('indexed', None),
                )  # Update the status field in case of conflict
            )
            await session.execute(stmt)
        await session.commit()

async def get_random_summary():
    try:
        async with SessionLocal() as session:
            # Query the VerifiedReference table and get all summaries
            result = await session.execute(select(VerifiedReference.summary))  # Query only the summary field
            summaries = result.scalars().all()  # Fetch all summaries as a list

            if not summaries:
                raise Exception("No summaries found in the database")

            # Randomly select a summary from the list
            random_summary = random.choice(summaries)
            return random_summary

    except Exception as e:
        # Handle any potential exceptions
        logger.error(f"Error fetching random summary: {e}")
        return None

# Entry point for running the script
async def random_add_new_references(api_key: Optional[str] = None):
    logger.info("Random add new references")

    subject = await get_random_summary()
    logger.info(f"SUBJECT: {subject}")
    num_references = 50
    result = await get_references(subject, num_references, api_key=api_key)
    
    if result:
        logger.info("Structured Output:")
        logger.info(json.dumps(result, indent=2))

        new_references = result["references"]
        await save_references(new_references)
        logger.info(f"Added {len(new_references)} references")
    else:
        logger.error("Error: Unable to process response.")

async def retrieve():
    """Run random_add_new_references for both API keys concurrently."""
    await random_add_new_references()

def retrieve_sync():
    asyncio.run(retrieve())

# Main entry point
if __name__ == "__main__":
    load_dotenv()
    retrieve_sync()
    