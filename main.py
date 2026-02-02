from fastapi import FastAPI, UploadFile, File, Query
from io import BytesIO
import pandas as pd
from datetime import datetime, date, timedelta
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA = {}


# ========= IMPORTAÇÃO =========
@app.post("/importar-planilha")
async def importar_planilha(file: UploadFile = File(...)):
    content = await file.read()
    excel = pd.ExcelFile(BytesIO(content))

    df = pd.read_excel(
        excel,
        sheet_name="Títulos por Origem",
        header=1
    )

    DATA["raw"] = df

    return {
        "status": "ok",
        "linhas_lidas": int(len(df)),
        "colunas": df.columns.tolist()
    }


# ========= DASHBOARD DO DIA =========
@app.get("/dashboard/pagamentos-dia")
def dashboard_dia(data: date = Query(...)):
    if "raw" not in DATA:
        return {"erro": "nenhuma planilha carregada"}

    df = DATA["raw"].copy()

    # --- NORMALIZAÇÕES (SEM DROP) ---
    df["Filial"] = pd.to_numeric(df["Filial"], errors="coerce")
    df["SALDO"] = pd.to_numeric(df["Saldo"], errors="coerce").fillna(0)

    # Vencimento REAL como datetime (mantém hora)
    df["VENC_REAL_DT"] = pd.to_datetime(
        df["Venc. Real"], dayfirst=True, errors="coerce"
    )

    # --- FILTRO POR INTERVALO DO DIA (COMO EXCEL) ---
    ini = datetime.combine(data, datetime.min.time())
    fim = ini + timedelta(days=1)

    mask_dia = (df["VENC_REAL_DT"] >= ini) & (df["VENC_REAL_DT"] < fim)
    df_dia = df[mask_dia]

    total_geral = float(df_dia["SALDO"].sum())

    filiais = []
    for filial in sorted(df_dia["Filial"].dropna().unique()):
        g = df_dia[df_dia["Filial"] == filial]
        total_filial = float(g["SALDO"].sum())

        tipos = []
        for tipo in g["Tipo"].dropna().unique():
            gt = g[g["Tipo"] == tipo]
            valor = float(gt["SALDO"].sum())
            tipos.append({
                "tipo": str(tipo),
                "valor": valor,
                "percentual": round((valor / total_filial * 100), 2) if total_filial else 0
            })

        filiais.append({
            "codigo": int(filial),
            "total": total_filial,
            "tipos_documento": tipos
        })

    return {
        "data": str(data),
        "total_geral": total_geral,
        "linhas_consideradas": int(len(df_dia)),
        "filiais": filiais
    }


# ========= DETALHE DA FILIAL =========
@app.get("/dashboard/filial/{codigo}")
def dashboard_filial(codigo: int, data: date = Query(...)):
    if "raw" not in DATA:
        return {"erro": "nenhuma planilha carregada"}

    df = DATA["raw"].copy()

    df["Filial"] = pd.to_numeric(df["Filial"], errors="coerce")
    df["SALDO"] = pd.to_numeric(df["Saldo"], errors="coerce").fillna(0)
    df["VENC_REAL_DT"] = pd.to_datetime(
        df["Venc. Real"], dayfirst=True, errors="coerce"
    )

    ini = datetime.combine(data, datetime.min.time())
    fim = ini + timedelta(days=1)

    df_f = df[
        (df["Filial"] == codigo) &
        (df["VENC_REAL_DT"] >= ini) &
        (df["VENC_REAL_DT"] < fim)
    ]

    titulos = df_f[[
        "Titulo",
        "Tipo",
        "Nome Fornecedor",
        "SALDO",
        "Venc. Real"
    ]].to_dict(orient="records")

    return {
        "filial": codigo,
        "data": str(data),
        "total_filial": float(df_f["SALDO"].sum()),
        "linhas_consideradas": int(len(df_f)),
        "titulos": titulos
    }

