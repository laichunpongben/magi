# llm_agents.py

from typing import Optional

from pydantic import BaseModel
from phi.agent import Agent
from phi.vectordb.pgvector import PgVector
from phi.vectordb.search import SearchType

from knowledge_base import KnowledgeBase
from utils.llm_helper import get_llm_model, get_embedder
from config import POSTGRES_CONNECTION

def setup_search_agent(
    api_key: Optional[str] = None, 
    num_documents: Optional[int] = 5, 
    search_type: SearchType = SearchType.vector, 
    vector_score_weight: float = 0.5
    ):
    # Set up vector database and embedder
    vector_db = PgVector(
        table_name="documents",
        db_url=POSTGRES_CONNECTION,
        embedder=get_embedder(api_key=api_key),
        search_type=search_type,
        vector_score_weight=vector_score_weight,
    )
    
    # Initialize KnowledgeBase directly in the agent
    kb = KnowledgeBase(sources=[], vector_db=vector_db)
    if num_documents is not None:
        kb.num_documents = num_documents
    
    # Set up the search agent with knowledge and search_knowledge params
    agent = Agent(
        model=get_llm_model(api_key=api_key),
        knowledge=kb,
        search_knowledge=True,
    )
    
    return agent

def setup_structured_output_agent(api_key: Optional[str] = None, response_format: Optional[BaseModel] = None):
    agent = Agent(
        model=get_llm_model(api_key=api_key, response_format=response_format, structured_outputs=True),
    )
    return agent

def setup_agent(api_key: Optional[str] = None):
    agent = Agent(
        model=get_llm_model(api_key=api_key),
    )
    return agent