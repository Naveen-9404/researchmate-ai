from app.core.config import settings
from app.core.http_client import get_shared_openai_client, retry_with_backoff


async def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """
    Generates 1536-dimensional embeddings using OpenAI AsyncOpenAI API.
    Compatible with OpenAI or Google Gemini (via OpenAI-compatible endpoint).
    Raises ValueError when OPENAI_API_KEY is not configured so tests can mock it.
    """
    if not settings.OPENAI_API_KEY or not settings.OPENAI_API_KEY.strip():
        raise ValueError("OPENAI_API_KEY is not configured")

    if not texts:
        return []

    client = get_shared_openai_client()
    embeddings: list[list[float]] = []
    batch_size = 100

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        response = await retry_with_backoff(
            lambda b=batch: client.embeddings.create(
                input=b,
                model=settings.OPENAI_EMBEDDING_MODEL,
                dimensions=settings.OPENAI_EMBEDDING_DIMENSIONS,
            ),
            operation_name=f"embeddings({settings.OPENAI_EMBEDDING_MODEL})",
        )
        data_items = list(response.data)
        # Safely sort by index only if every item has an integer index (guards against None from Gemini or mocks)
        if all(isinstance(getattr(item, "index", None), int) for item in data_items):
            data_items.sort(key=lambda x: x.index)
        embeddings.extend([item.embedding for item in data_items])

    return embeddings
