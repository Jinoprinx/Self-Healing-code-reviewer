"""Application entry point for starting the API server."""

from __future__ import annotations

import asyncio
import sys

import uvicorn

from reviewer.config import get_settings
from reviewer.database import close_db, init_db
from reviewer.logging import get_logger, setup_logging

logger = get_logger(__name__)


async def startup() -> None:
    """Initialize core database and logging dependencies."""
    settings = get_settings()
    
    # Configure logs format based on debug environment
    setup_logging(
        log_level=settings.log_level,
        json_output=not settings.debug,
    )
    
    logger.info(
        "starting_self_healing_reviewer",
        mode=settings.app_mode.value,
        debug=settings.debug,
    )
    
    # Initialize DB schemas
    try:
        await init_db()
        logger.info("database_tables_initialized")
    except Exception as e:
        logger.error("database_init_failed", error=str(e))
        raise


async def shutdown() -> None:
    """Disconnect connection pools on shutdown."""
    logger.info("shutting_down_reviewer")
    await close_db()
    logger.info("shutdown_complete")


def run_api_server() -> None:
    """Start the FastAPI uvicorn application server."""
    settings = get_settings()
    
    uvicorn.run(
        "reviewer.api:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )


def main() -> None:
    """Main CLI entry command."""
    settings = get_settings()
    
    # Print startup ASCII banner (safe for Windows CP1252 consoles)
    print(
        r"""
    +---------------------------------------------------+
    |   Self-Healing Code Reviewer v1.0.0               |
    |   Autonomous AI Pull Request review auditor       |
    |---------------------------------------------------|
    |   Mode: {mode:<42s}|
    |   Port: {port:<42d}|
    +---------------------------------------------------+
    """.format(
            mode=settings.app_mode.value.upper(),
            port=settings.api_port,
        )
    )
    
    # Initialize async dependencies
    asyncio.run(startup())
    
    # Run the blocking FastAPI server
    try:
        run_api_server()
    except KeyboardInterrupt:
        logger.info("server_interrupted_by_user")
    finally:
        asyncio.run(shutdown())


if __name__ == "__main__":
    main()
