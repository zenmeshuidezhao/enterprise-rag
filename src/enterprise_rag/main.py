from fastapi import FastAPI

from enterprise_rag.api.v1.router import router as v1_router
from enterprise_rag.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name, debug=settings.debug)

app.include_router(v1_router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "Welcome to Enterprise RAG"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "enterprise_rag.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
