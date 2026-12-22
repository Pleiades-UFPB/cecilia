"""Cliente do espelho de dados do grupo (Raspberry Pi do Pleiades).

O espelho guarda cópias byte a byte de data/raw/ e data/interim/, seladas com SHA-256
(arquivo SHA256SUMS na raiz). Baixar dele evita repetir consultas ao Gaia/VizieR que o
grupo já fez. Todo arquivo baixado é conferido contra o SHA256SUMS antes de ir para data/.

    uv run python -m cecilia.data_assembly.espelho status    compara data/ com o espelho
    uv run python -m cecilia.data_assembly.espelho interim   baixa as tabelas de data/interim/

fetch_raw, pleiades_region e plot_pleiades_photo também usam o espelho primeiro, e só
consultam a fonte original quando ele não pode ser usado.

Variáveis de ambiente:

    CECILIA_ESPELHO_SENHA   senha do usuário "cecilia" (peça ao mantenedor). Sem ela, o
                            espelho não é usado. Nunca coloque a senha no código.
    CECILIA_ESPELHO_URL     endereço do espelho (padrão: URL_PADRAO abaixo)
    CECILIA_SEM_ESPELHO=1   ignora o espelho e usa sempre a fonte original

Uma senha recusada (401) desliga o espelho até o fim da execução: o servidor bloqueia o
endereço depois de várias senhas erradas seguidas.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[3]  # raiz do repositório
DATA = ROOT / "data"
URL_PADRAO = "https://pleiadesufpb.hopto.org"
USUARIO = "cecilia"

# Estado de uma execução: motivo de desligamento (após um 401) e o que já foi lido do espelho.
_estado: dict = {"desligado": None, "sums": None, "manifestos": {}}


class Indisponivel(Exception):
    """O espelho não pode ser usado agora (fora do ar, senha recusada, erro HTTP)."""


def log(msg: str) -> None:
    agora = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{agora}] {msg}", flush=True)


def reiniciar() -> None:
    """Esquece o estado da execução (usado nos testes)."""
    _estado.update(desligado=None, sums=None, manifestos={})


def url_base() -> str:
    return os.environ.get("CECILIA_ESPELHO_URL", URL_PADRAO).rstrip("/")


def _senha() -> str | None:
    return os.environ.get("CECILIA_ESPELHO_SENHA") or None


def motivo_desligado() -> str | None:
    """Por que o espelho não será usado, ou None se ele pode ser usado."""
    if os.environ.get("CECILIA_SEM_ESPELHO") == "1":
        return "espelho desligado (--fonte-original ou CECILIA_SEM_ESPELHO=1)"
    if _estado["desligado"]:
        return _estado["desligado"]
    if not _senha():
        return "CECILIA_ESPELHO_SENHA não definida (peça a senha do espelho ao mantenedor)"
    return None


def _desligar(motivo: str) -> None:
    _estado["desligado"] = motivo


# ------------------------------------------------------------------ funções puras


def ler_sha256sums(texto: str) -> dict[str, str]:
    """Lê o formato do `sha256sum`: "<hash>  <caminho>" → {caminho: hash}."""
    out = {}
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        h, caminho = linha.split(maxsplit=1)
        caminho = caminho.lstrip("*")  # modo binário do sha256sum
        if caminho.startswith("./"):
            caminho = caminho[2:]
        out[caminho] = h.lower()
    return out


def ler_manifesto(texto: str) -> dict[str, dict]:
    """MANIFEST.jsonl → {arquivo: última linha registrada para ele}."""
    out = {}
    for linha in texto.splitlines():
        if linha.strip():
            entrada = json.loads(linha)
            out[entrada["file"]] = entrada
    return out


def sha256_arquivo(path: Path, bloco: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(bloco):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ acesso à rede


def _autorizacao() -> dict[str, str]:
    """Cabeçalho Basic auth. A senha fica só na memória deste processo: nunca vai para a
    linha de comando de outro programa (visível no `ps`), para logs ou para mensagens."""
    token = base64.b64encode(f"{USUARIO}:{_senha()}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def _ler_texto(rel: str) -> str | None:
    """Arquivo pequeno do espelho como texto; None se não existir (404)."""
    req = urllib.request.Request(f"{url_base()}/{rel}", headers=_autorizacao())
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode()
    except urllib.error.HTTPError as e:
        if e.code == 401:
            _desligar("senha recusada pelo espelho (401); confira CECILIA_ESPELHO_SENHA")
            raise Indisponivel(_estado["desligado"]) from None
        if e.code == 404:
            return None
        raise Indisponivel(f"espelho respondeu HTTP {e.code}") from None
    except (urllib.error.URLError, OSError) as e:
        motivo = getattr(e, "reason", e)
        _desligar(f"espelho inacessível ({motivo})")
        raise Indisponivel(_estado["desligado"]) from None


def sums() -> dict[str, str]:
    """SHA256SUMS do espelho, lido uma vez por execução."""
    if _estado["sums"] is None:
        texto = _ler_texto("SHA256SUMS")
        if texto is None:
            raise Indisponivel("espelho sem SHA256SUMS")
        _estado["sums"] = ler_sha256sums(texto)
    return _estado["sums"]


def manifesto_remoto(pasta: str) -> dict[str, dict]:
    """MANIFEST.jsonl de raw/ ou interim/ no espelho, lido uma vez por execução."""
    if pasta not in _estado["manifestos"]:
        texto = _ler_texto(f"{pasta}/MANIFEST.jsonl") or ""
        _estado["manifestos"][pasta] = ler_manifesto(texto)
    return _estado["manifestos"][pasta]


def registrar(rel: str, sha: str, manifesto_local: Path) -> None:
    """Acrescenta ao manifesto local a linha original do arquivo, mais de onde veio a cópia."""
    arquivo = f"data/{rel}"
    entrada = dict(manifesto_remoto(rel.split("/")[0]).get(arquivo, {}))
    if not entrada:
        entrada = {"source": "desconhecida (sem linha no MANIFEST.jsonl do espelho)"}
    entrada["file"] = arquivo
    entrada["via"] = f"{url_base()}/{rel}"
    entrada["sha256"] = sha
    entrada["copiado_em"] = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifesto_local.parent.mkdir(parents=True, exist_ok=True)
    with manifesto_local.open("a") as f:
        f.write(json.dumps(entrada, ensure_ascii=False) + "\n")


def _baixar(url: str, part: Path, nome: str) -> None:
    """Baixa `url` para `part`, retomando de onde parou, com barra de progresso.

    A barra (tqdm) mostra quanto já veio, a velocidade atual e o tempo restante. Se a
    conexão cair, tenta de novo até 3 vezes a partir do que já está em `part`.
    """
    for tentativa in range(1, 4):
        inicio = part.stat().st_size if part.exists() else 0
        cabecalhos = _autorizacao()
        if inicio:
            cabecalhos["Range"] = f"bytes={inicio}-"
        try:
            req = urllib.request.Request(url, headers=cabecalhos)
            with urllib.request.urlopen(req, timeout=60) as r:
                if r.status == 200:
                    inicio = 0  # o servidor ignorou o Range: recomeça do zero
                resto = int(r.headers.get("Content-Length") or 0)
                barra = tqdm(
                    total=inicio + resto or None,
                    initial=inicio,
                    desc=nome,
                    unit="B",
                    unit_scale=True,
                    unit_divisor=1024,
                    dynamic_ncols=True,
                )
                with part.open("ab" if inicio else "wb") as f, barra:
                    while bloco := r.read(1 << 20):
                        f.write(bloco)
                        barra.update(len(bloco))
            return
        except urllib.error.HTTPError as e:
            if e.code == 416:
                return  # o .part já está completo; o SHA-256 decide
            if e.code == 401:
                _desligar("senha recusada pelo espelho (401); confira CECILIA_ESPELHO_SENHA")
                raise Indisponivel(_estado["desligado"]) from None
            raise Indisponivel(f"falha ao baixar {nome} (HTTP {e.code})") from None
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            motivo = getattr(e, "reason", e)
            if tentativa == 3:
                _desligar(f"espelho inacessível ({motivo})")
                raise Indisponivel(_estado["desligado"]) from None
            log(f"conexão caiu ({motivo}); tentando de novo em 5 s")
            time.sleep(5)


def obter(rel: str, destino: Path, manifesto_local: Path | None = None) -> bool:
    """Coloca `rel` (ex.: "raw/apokasc3_table4.parquet") do espelho em `destino`.

    Devolve True só se o arquivo foi baixado e o SHA-256 bate com o SHA256SUMS. Qualquer
    problema (espelho fora, sem senha, sem o arquivo, hash diferente) vira False com o
    motivo numa linha; quem chamou segue com a fonte original.
    """
    motivo = motivo_desligado()
    if motivo:
        log(f"espelho: {motivo}; usando a fonte original")
        return False
    try:
        esperado = sums().get(rel)
        if esperado is None:
            log(f"espelho não tem {rel}; usando a fonte original")
            return False
        destino.parent.mkdir(parents=True, exist_ok=True)
        part = destino.with_name(destino.name + ".part")
        log(f"baixando {rel} do espelho")
        _baixar(f"{url_base()}/{rel}", part, Path(rel).name)
        sha = sha256_arquivo(part)
        if sha != esperado:
            part.unlink()
            log(f"SHA-256 de {rel} não confere com o espelho; arquivo descartado")
            return False
        part.rename(destino)
        if manifesto_local is not None:
            registrar(rel, sha, manifesto_local)
        log(f"{rel}: do espelho, SHA-256 conferido")
        return True
    except Indisponivel as e:
        log(f"espelho: {e}; usando a fonte original")
        return False


# ------------------------------------------------------------------ comandos


def _arquivos(pasta: str) -> list[str]:
    return sorted(
        r for r in sums() if r.startswith(f"{pasta}/") and not r.endswith("MANIFEST.jsonl")
    )


def cmd_status() -> int:
    for rel in _arquivos("raw") + _arquivos("interim"):
        local = DATA / rel
        if not local.exists():
            estado = "ausente"
        elif sha256_arquivo(local) == sums()[rel]:
            estado = "igual"
        else:
            estado = "DIFERENTE"
        print(f"{estado:10} data/{rel}", flush=True)
    return 0


def cmd_interim(forcar: bool) -> int:
    falhas = 0
    for rel in _arquivos("interim"):
        local = DATA / rel
        if local.exists():
            if sha256_arquivo(local) == sums()[rel]:
                log(f"data/{rel} igual ao espelho, pulando")
                continue
            if not forcar:
                log(f"data/{rel} difere do espelho; mantido (use --forcar para substituir)")
                continue
            local.unlink()
        if not obter(rel, local, DATA / "interim" / "MANIFEST.jsonl"):
            falhas += 1
    return 1 if falhas else 0


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="compara data/raw e data/interim com o espelho")
    p = sub.add_parser("interim", help="baixa as tabelas de data/interim/ do espelho")
    p.add_argument("--forcar", action="store_true", help="substitui arquivos locais diferentes")
    a = ap.parse_args()

    motivo = motivo_desligado()
    if motivo:
        sys.exit(f"espelho: {motivo}")
    try:
        sums()
    except Indisponivel as e:
        sys.exit(f"espelho: {e}")
    try:
        sys.exit(cmd_status() if a.cmd == "status" else cmd_interim(a.forcar))
    except KeyboardInterrupt:
        sys.exit("\ninterrompido; rode o mesmo comando de novo para continuar de onde parou")


if __name__ == "__main__":
    main()
