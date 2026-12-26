import os
from flask import Flask, request, jsonify
import faiss
from sentence_transformers import SentenceTransformer
import anthropic

app = Flask(__name__)

embed_model = SentenceTransformer("all-MiniLM-L6-v2")
anthropic_client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
index = faiss.IndexFlatL2(384)

@app.route("/ask", methods=["POST"])
def ask_question():
    data = request.get_json() or {}
    q = data.get("question", "")
    
    # Retrieve
    q_vec = embed_model.encode([q])
    D, I = index.search(q_vec, k=2)
    contexts = ["Dummy retrieved document context from FAISS index"]
    
    msg = anthropic_client.messages.create(
        model="claude-3-haiku-20240307",
        max_tokens=256,
        messages=[{"role": "user", "content": q}]
    )
    answer = msg.content[0].text
    return jsonify({"answer": answer, "contexts": contexts})

if __name__ == "__main__":
    app.run(port=5000)
