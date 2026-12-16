from pathlib import Path
import uuid
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
LOG_EXTENSOES = {".log"}

app = FastAPI()

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    nome = f"temp{ext}"
    destino = UPLOAD_DIR / nome

    tamanho = 0
    with destino.open("wb") as f:
        while chunk := await file.read(1024 * 1024):
            tamanho += len(chunk)
            f.write(chunk)

    return {"id": nome, "original": file.filename, "bytes": tamanho}

@app.get("/files/{nome}")
def download(nome: str):
    caminho = (UPLOAD_DIR / nome).resolve()
    if caminho.parent != UPLOAD_DIR.resolve() or not caminho.is_file():
        raise HTTPException(404, "Não encontrado")
    return FileResponse(caminho)

@app.post("/upload-log")
async def upload_log(file: UploadFile = File(...)):
    nome = Path(file.filename or "").name  # remove qualquer caminho enviado
    ext = Path(nome).suffix.lower()
    if not nome or ext not in LOG_EXTENSOES:
        raise HTTPException(400, "Apenas arquivos .log são aceitos")

    destino = LOG_DIR / nome
    temp = LOG_DIR / f".{uuid.uuid4().hex}.tmp"

    tamanho = 0
    try:
        with temp.open("wb") as f:
            while chunk := await file.read(1024 * 1024):
                tamanho += len(chunk)
                
                if b"\x00" in chunk:
                    raise HTTPException(400, "O arquivo não parece ser um log de texto")
                f.write(chunk)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise

    temp.replace(destino)  # sobrescreve o log existente de forma atômica
    return {"id": nome, "original": file.filename, "bytes": tamanho}

@app.get("/logs/{nome}")
def download_log(nome: str):
    caminho = (LOG_DIR / nome).resolve()
    if caminho.parent != LOG_DIR.resolve() or not caminho.is_file():
        raise HTTPException(404, "Não encontrado")
    return FileResponse(caminho, media_type="text/plain")