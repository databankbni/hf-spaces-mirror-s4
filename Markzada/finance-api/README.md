---
title: Finance API
emoji: 💰
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
license: mit
---

# Dashboard Financeiro

Dashboard web que lê a planilha `FechamentoCaixa2026.xlsx` diretamente do Google Drive e atualiza automaticamente quando o arquivo é alterado.

---

## Pré-requisitos

- Python 3.11+
- Node.js 18+
- Conta Google com o arquivo no Google Drive

---

## 1. Configurar o Google Drive API

### 1.1 Criar projeto no Google Cloud Console

1. Acesse [console.cloud.google.com](https://console.cloud.google.com)
2. Clique em **"Novo Projeto"**, dê um nome (ex: `dashboard-financeiro`) e crie
3. No menu lateral, vá em **"APIs e Serviços" → "Biblioteca"**
4. Busque por **"Google Drive API"** e clique em **"Ativar"**

### 1.2 Criar Service Account

1. Vá em **"APIs e Serviços" → "Credenciais"**
2. Clique em **"Criar Credenciais" → "Conta de serviço"**
3. Dê um nome (ex: `dashboard-reader`) e clique em **"Criar e continuar"**
4. Em "Conceder acesso", selecione o papel **"Visualizador"** e clique em **"Concluir"**
5. Na lista de contas de serviço, clique na que você criou
6. Vá na aba **"Chaves"** → **"Adicionar chave" → "Criar nova chave"**
7. Selecione **JSON** e clique em **"Criar"** — o arquivo será baixado automaticamente

### 1.3 Compartilhar a planilha com a Service Account

1. Abra o arquivo `credentials.json` baixado e copie o valor de `"client_email"`
   - Exemplo: `dashboard-reader@dashboard-financeiro.iam.gserviceaccount.com`
2. No Google Drive, clique com o botão direito na planilha → **"Compartilhar"**
3. Cole o e-mail da service account e defina permissão como **"Visualizador"**
4. Clique em **"Enviar"**

### 1.4 Copiar o File ID da planilha

Na URL do arquivo no Google Drive:
```
https://drive.google.com/file/d/1Y97WcdxZlv3bVKNqMeBMix7Z8DXpeITUQNkaRf5HQfg/view
                                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                                  Este é o FILE ID
```

---

## 2. Rodar localmente

### Backend

```bash
cd backend

# Copiar o arquivo de variáveis de ambiente
cp .env.example .env
```

Edite o arquivo `.env`:
```
GOOGLE_CREDENTIALS_JSON=<cole aqui o conteúdo INTEIRO do credentials.json, em uma única linha>
DRIVE_FILE_ID=<cole aqui o File ID>
FRONTEND_URL=http://localhost:5173
POLL_INTERVAL_SECONDS=300
```

> **Dica:** Para transformar o JSON em uma linha, no PowerShell:
> ```powershell
> (Get-Content credentials.json -Raw) -replace "`r`n|`n", "" | Set-Clipboard
> ```

```bash
# Instalar dependências
pip install -r requirements.txt

# Iniciar o servidor
uvicorn main:app --reload
```

O backend estará em `http://localhost:8000`. Teste em `http://localhost:8000/health`.

### Frontend

```bash
cd frontend

# Instalar dependências
npm install

# Iniciar o servidor de desenvolvimento
npm run dev
```

Acesse `http://localhost:5173`.

---

## 3. Deploy na nuvem (Render + Vercel)

### 3.1 Backend no Render

1. Acesse [render.com](https://render.com) e crie uma conta
2. Clique em **"New" → "Web Service"**
3. Conecte seu repositório GitHub (ou faça upload do código)
4. Configure:
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Em **"Environment Variables"**, adicione:
   - `GOOGLE_CREDENTIALS_JSON` = conteúdo do JSON (em uma linha)
   - `DRIVE_FILE_ID` = ID do arquivo
   - `FRONTEND_URL` = URL do seu Vercel (preencha depois)
6. Clique em **"Create Web Service"**
7. Anote a URL gerada (ex: `https://dashboard-financeiro.onrender.com`)

### 3.2 Frontend no Vercel

1. Acesse [vercel.com](https://vercel.com) e crie uma conta
2. Clique em **"New Project"** e importe o repositório
3. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** Vite
4. Em **"Environment Variables"**, adicione:
   - `VITE_API_URL` = URL do Render (ex: `https://dashboard-financeiro.onrender.com`)
5. Clique em **"Deploy"**
6. Copie a URL gerada (ex: `https://dashboard-financeiro.vercel.app`)

### 3.3 Atualizar CORS no Render

Volte ao Render e atualize a variável `FRONTEND_URL` com a URL do Vercel.

---

## Estrutura do Projeto

```
financas/
  backend/
    main.py           # FastAPI: endpoints REST + SSE
    excel_reader.py   # Leitura e normalização das abas do Excel
    drive_client.py   # Download via Google Drive API
    scheduler.py      # Polling a cada 5 min + broadcast SSE
    models.py         # Schemas Pydantic
    requirements.txt
    .env.example
  frontend/
    src/
      components/     # KPICard, FilterBar, Header, gráficos
      hooks/          # useSSE, useFinanceData
      pages/          # Dashboard
```

## Como funciona a atualização automática

1. O backend verifica o campo `modifiedTime` do arquivo no Google Drive a cada 5 minutos
2. Se o arquivo foi alterado, faz o download e reparseia todos os dados em memória
3. Envia um evento SSE para todos os navegadores conectados
4. O frontend recebe o evento e recarrega os dados automaticamente, sem precisar atualizar a página

---

## Endpoints da API

| Rota | Descrição |
|---|---|
| `GET /health` | Status do servidor |
| `GET /api/summary` | KPIs anuais (receita, despesa, lucro) |
| `GET /api/monthly` | Dados mensais para os gráficos |
| `GET /api/breakdown?type=receita&month=1` | Detalhamento por categoria |
| `GET /events` | Stream SSE para atualizações em tempo real |
