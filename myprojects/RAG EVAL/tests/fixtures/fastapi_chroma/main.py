import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import chromadb
from openai import OpenAI

app = FastAPI(title="FastAPI Chroma RAG Service")

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(name="knowledge")

class QueryRequest(BaseModel):
    question: str

class QueryResponse(BaseModel):
    answer: str
    contexts: list[str]

@app.post("/query", response_model=QueryResponse)
def query_rag(req: QueryRequest):
    # Simulated RAG query
    results = collection.query(query_texts=[req.question], n_results=3)
    retrieved_contexts = results.get("documents", [[]])[0]
    
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": req.question}]
    )
    return {
        "answer": response.choices[0].message.content,
        "contexts": retrieved_contexts
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8001)
