"""Vector database manager for coding guidelines and style rules using Chroma DB."""

from __future__ import annotations

import os
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_core.embeddings import Embeddings

from reviewer.config import get_settings
from reviewer.logging import get_logger

logger = get_logger(__name__)


class HashEmbeddingFunction(Embeddings):
    """Deterministic hashing-based embedding generator for zero-dependency local runs.

    KEY LESSON: Zero-Dependency Fallback Patterns
    ─────────────────────────────────────────────
    Downloading sentence-transformers or hitting OpenAI APIs in demo mode creates
    high cold-start latency, requires API keys, or downloads hundreds of MBs.
    By using a custom deterministic vector generator based on text hashing,
    we ensure recruiters can run the vector store locally in milliseconds
    with zero external dependencies or API keys.
    """

    def __init__(self, dimension: int = 128):
        self.dimension = dimension

    def _generate_vector(self, text: str) -> list[float]:
        """Convert a string into a deterministic mock vector of given dimension."""
        # Simple hash-based deterministic mock vector
        vector = [0.0] * self.dimension
        text_bytes = text.encode("utf-8")
        
        # Seed values based on text content
        seed = sum(text_bytes) or 1
        
        for i in range(self.dimension):
            # Compute a pseudo-random value based on seed and index
            val = (seed * (i + 1) * 31) % 1000
            vector[i] = (val / 500.0) - 1.0  # Normalize between -1.0 and 1.0
            
        # Normalize vector length
        magnitude = sum(x * x for x in vector) ** 0.5
        if magnitude > 0:
            vector = [x / magnitude for x in vector]
            
        return vector

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of document strings."""
        return [self._generate_vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string."""
        return self._generate_vector(text)


class StyleGuideStore:
    """Manages index operations for company style guides in Chroma DB."""

    def __init__(self):
        self.settings = get_settings()
        self.chroma_dir = self.settings.chroma_path
        
        # Ensure directory path exists
        os.makedirs(self.chroma_dir, exist_ok=True)
        
        # Choose embedding model
        if self.settings.openai_api_key.get_secret_value() and not self.settings.is_demo:
            from langchain_openai import OpenAIEmbeddings
            self.embeddings = OpenAIEmbeddings(
                openai_api_key=self.settings.openai_api_key.get_secret_value()
            )
            logger.info("vectorstore_initialized", embeddings="openai")
        else:
            self.embeddings = HashEmbeddingFunction()
            logger.info("vectorstore_initialized", embeddings="hash_mock")
            
        # Initialize direct Chroma client (Client/Server or PersistentClient depending on mode)
        self.client = chromadb.PersistentClient(
            path=self.chroma_dir,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
        
        # Get or create the coding style rules collection
        self.collection = self.client.get_or_create_collection(
            name="coding_style_rules",
            metadata={"hnsw:space": "cosine"}
        )

    def add_rule(
        self,
        rule_id: str,
        title: str,
        category: str,
        description: str,
        example_code: str,
    ) -> None:
        """Add or update a single coding style rule in the index."""
        # Bundle text content for semantic indexing
        document_text = f"Rule: {title}\nCategory: {category}\nDescription: {description}\nCode Example:\n{example_code}"
        
        # Generate embedding vector
        embedding = self.embeddings.embed_query(document_text)
        
        # Prepare metadata
        metadata = {
            "title": title,
            "category": category,
            "description": description,
            "example_code": example_code
        }
        
        # Upsert rule into collection
        self.collection.upsert(
            ids=[rule_id],
            documents=[document_text],
            embeddings=[embedding],
            metadatas=[metadata]
        )
        logger.info("style_rule_added", rule_id=rule_id, title=title)

    def query_similar_rules(self, code_snippet: str, limit: int = 3) -> list[dict[str, Any]]:
        """Retrieve coding rules with semantic overlap to the given code snippet."""
        if not code_snippet.strip():
            return []
            
        # Embed the query snippet
        query_embedding = self.embeddings.embed_query(code_snippet)
        
        # Execute vector search
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=limit
        )
        
        rules = []
        if results and results["ids"] and len(results["ids"][0]) > 0:
            for i in range(len(results["ids"][0])):
                rule_id = results["ids"][0][i]
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                document = results["documents"][0][i] if results["documents"] else ""
                distance = results["distances"][0][i] if results["distances"] else 1.0
                
                rules.append({
                    "rule_id": rule_id,
                    "title": metadata.get("title", ""),
                    "category": metadata.get("category", ""),
                    "description": metadata.get("description", ""),
                    "example_code": metadata.get("example_code", ""),
                    "document": document,
                    "distance": distance
                })
                
        return rules

    def get_all_rules(self) -> list[dict[str, Any]]:
        """Fetch all indexed rules in the vector database."""
        results = self.collection.get()
        rules = []
        if results and results["ids"]:
            for i in range(len(results["ids"])):
                rule_id = results["ids"][i]
                metadata = results["metadatas"][i] if results["metadatas"] else {}
                rules.append({
                    "rule_id": rule_id,
                    "title": metadata.get("title", ""),
                    "category": metadata.get("category", ""),
                    "description": metadata.get("description", ""),
                    "example_code": metadata.get("example_code", ""),
                })
        return rules

    def seed_default_rules(self) -> None:
        """Populate the vector store with standard production review rules."""
        default_rules = {
            "pep8_naming": {
                "title": "Variable and Function Naming Convention",
                "category": "Style (PEP8)",
                "description": "Variables, parameters, and function names must use snake_case naming style. Class names must use CamelCase naming style.",
                "example_code": "# BAD\ndef getPRNumber():\n    PrID = 1\n    return PrID\n\n# GOOD\ndef get_pr_number():\n    pr_id = 1\n    return pr_id"
            },
            "security_sql_injection": {
                "title": "Prevent SQL Injection Attacks",
                "category": "Security",
                "description": "Never format queries dynamically using raw string formatting or concatenation. Always use parametrized parameters, bind values, or an ORM like SQLAlchemy.",
                "example_code": "# BAD\nquery = f\"SELECT * FROM users WHERE email = '{user_email}'\"\nresult = await session.execute(text(query))\n\n# GOOD\nquery = select(UserRecord).where(UserRecord.email == user_email)\nresult = await session.execute(query)"
            },
            "security_hardcoded_secrets": {
                "title": "Avoid Hardcoded Credentials",
                "category": "Security",
                "description": "Sensitive credentials, passwords, API tokens, and secret keys must not be hardcoded in files. Always load them from environment variables via configuration modules.",
                "example_code": "# BAD\nGITHUB_TOKEN = \"ghp_12345abcde67890\"\n\n# GOOD\nfrom reviewer.config import get_settings\nsettings = get_settings()\ngithub_token = settings.github_token.get_secret_value()"
            },
            "arch_repository_pattern": {
                "title": "Decouple DB Operations using Repository Pattern",
                "category": "Architecture",
                "description": "Database queries, inserts, and direct ORM session operations must be isolated in Repository classes. Business logic or AI agent graph nodes must call repositories, not query sessions directly.",
                "example_code": "# BAD\nasync def auditor_node(state):\n    session = state['db_session']\n    pr = await session.get(PullRequestRecord, id=state['pr_id'])\n\n# GOOD\nasync def auditor_node(state):\n    async with get_session() as session:\n        pr = await ReviewRepository.get_pr(session, state['pr_id'])"
            },
            "python_async_blocking": {
                "title": "Avoid Blocking Calls in Async Code",
                "category": "Performance",
                "description": "Synchronous, thread-blocking methods (e.g. time.sleep, synchronous requests.get) must not be executed inside async def blocks. Use asyncio equivalents or async-native HTTP libraries (e.g. httpx).",
                "example_code": "# BAD\nasync def process_pr():\n    time.sleep(5)  # Blocks event loop!\n    r = requests.get(url)\n\n# GOOD\nasync def process_pr():\n    await asyncio.sleep(5)\n    async with httpx.AsyncClient() as client:\n        r = await client.get(url)"
            }
        }
        
        for rule_id, rule in default_rules.items():
            self.add_rule(
                rule_id=rule_id,
                title=rule["title"],
                category=rule["category"],
                description=rule["description"],
                example_code=rule["example_code"]
            )
        logger.info("default_rules_seeded", count=len(default_rules))
