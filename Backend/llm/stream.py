from openai import AsyncOpenAI

from config import OPENAI_API_KEY, OPENAI_MODEL

client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global client
    if client is None:
        if not OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not configured.")
        client = AsyncOpenAI(api_key=OPENAI_API_KEY)
    return client


async def stream_response(system_prompt: str, context: list[str], query: str):
    """
    Async generator that yields tokens one by one.
    """

    messages = [ 
        {"role": "system", "content": system_prompt},
        {
            "role": "system",
            "content": "Context:\n" + "\n".join(context)
        },
        {"role": "user", "content": query}
    ]

    stream = await _get_client().chat.completions.create(
        model=OPENAI_MODEL,
        messages=messages,
        stream=True,
    )

    async for chunk in stream:
        delta = chunk.choices[0].delta
        if delta and delta.content:
            yield delta.content
