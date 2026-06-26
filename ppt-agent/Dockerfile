# PPT 生成エージェントのサンドボックス兼実行環境
# - Python: エージェントループ(OpenAI / Azure Blob)
# - Node:   pptxgenjs による .pptx 生成
# - LibreOffice: .pptx -> .pdf 変換(検証)
# - poppler-utils: pdftoppm(PDF -> 画像、目視検証用)
FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    nodejs npm \
    libreoffice \
    poppler-utils \
    fonts-liberation fonts-dejavu \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python 依存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Node 依存(pptxgenjs)
COPY package.json .
RUN npm install

# アプリ本体
COPY agent.py .
COPY skill/ ./skill/

# 作業ディレクトリ(AIが生成したファイルの置き場)
ENV PPT_AGENT_WORKDIR=/app/_work
RUN mkdir -p /app/_work

# 例: docker run -e OPENAI_API_KEY=... image "四半期レビューのプレゼンを3枚で"
ENTRYPOINT ["python", "agent.py"]
