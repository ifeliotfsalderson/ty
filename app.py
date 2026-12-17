from pathlib import Path
from datetime import datetime
import uuid
import zipfile
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

SCREENSHOT_DIR = Path("screenshots")
SCREENSHOT_DIR.mkdir(exist_ok=True)

LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
LOG_EXTENSOES = {".log"}

app = FastAPI()

@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()

    # próximo número livre: temp1.zip, temp2.zip, ...
    usados = [
        int(p.stem[4:]) for p in UPLOAD_DIR.glob(f"temp*{ext}")
        if p.suffix.lower() == ext and p.stem[4:].isdigit()
    ]
    n = max(usados, default=0) + 1

    # "xb" só cria se o arquivo não existir, então dois uploads ao mesmo tempo não pegam o mesmo número
    while True:
        nome = f"temp{n}{ext}"
        destino = UPLOAD_DIR / nome
        try:
            f = destino.open("xb")
            break
        except FileExistsError:
            n += 1

    tamanho = 0
    with f:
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

@app.post("/upload-screenshot")
async def upload_screenshot(file: UploadFile = File(...)):
    if Path(file.filename or "").suffix.lower() != ".zip":
        raise HTTPException(400, "Apenas arquivos .zip são aceitos")

    # nome = data/hora do upload: 2026-12-16_14-30-05.zip
    # se já existir um no mesmo segundo: 2026-12-16_14-30-05_2.zip, _3, ...
    base = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    n = 1

    # "xb" só cria se o arquivo não existir, então dois uploads ao mesmo tempo não pegam o mesmo nome
    while True:
        nome = f"{base}.zip" if n == 1 else f"{base}_{n}.zip"
        destino = SCREENSHOT_DIR / nome
        try:
            f = destino.open("xb")
            break
        except FileExistsError:
            n += 1

    tamanho = 0
    try:
        with f:
            while chunk := await file.read(1024 * 1024):
                tamanho += len(chunk)
                f.write(chunk)
        if not zipfile.is_zipfile(destino):
            raise HTTPException(400, "O arquivo não é um zip válido")
    except BaseException:
        destino.unlink(missing_ok=True)  # não deixa arquivo pela metade ou inválido
        raise

    return {"id": nome, "original": file.filename, "bytes": tamanho}

@app.get("/screenshots/{nome}")
def download_screenshot(nome: str):
    caminho = (SCREENSHOT_DIR / nome).resolve()
    if caminho.parent != SCREENSHOT_DIR.resolve() or not caminho.is_file():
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