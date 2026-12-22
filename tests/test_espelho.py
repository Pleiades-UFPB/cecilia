"""Testes do cliente do espelho, contra um servidor HTTP local (127.0.0.1), sem internet."""

from __future__ import annotations

import base64
import hashlib
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from cecilia.data_assembly import espelho

SENHA = 's3nh@-"SECRETA"\\x'  # aspas e barra invertida testam o escape na config do curl
CONTEUDO = b"PAR1 conteudo de teste" * 1000


class _Servidor(SimpleHTTPRequestHandler):
    """Serve um diretório exigindo Basic auth cecilia:SENHA; conta as requisições."""

    pedidos: list[str] = []

    def do_GET(self):  # noqa: N802 (nome exigido pelo http.server)
        self.pedidos.append(self.path)
        esperado = "Basic " + base64.b64encode(f"cecilia:{SENHA}".encode()).decode()
        if self.headers.get("Authorization") != esperado:
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="teste"')
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, *args):
        pass


@pytest.fixture
def servidor(tmp_path, monkeypatch):
    raiz = tmp_path / "espelho"
    (raiz / "raw").mkdir(parents=True)
    (raiz / "raw" / "a.parquet").write_bytes(CONTEUDO)
    (raiz / "raw" / "corrompido.parquet").write_bytes(b"outro conteudo")
    manifesto = {"file": "data/raw/a.parquet", "source": "Fonte X", "query": "Q", "rows": 7}
    (raiz / "raw" / "MANIFEST.jsonl").write_text(json.dumps(manifesto) + "\n")
    h = hashlib.sha256(CONTEUDO).hexdigest()
    (raiz / "SHA256SUMS").write_text(
        f"{h}  raw/a.parquet\n{'0' * 64}  raw/corrompido.parquet\n{'1' * 64}  raw/sumiu.parquet\n"
    )
    _Servidor.pedidos = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Servidor, directory=str(raiz)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("CECILIA_ESPELHO_URL", f"http://127.0.0.1:{srv.server_address[1]}")
    monkeypatch.setenv("CECILIA_ESPELHO_SENHA", SENHA)
    monkeypatch.delenv("CECILIA_SEM_ESPELHO", raising=False)
    espelho.reiniciar()
    yield tmp_path / "data"
    srv.shutdown()
    espelho.reiniciar()


def test_ler_sha256sums():
    texto = "ABC  raw/a.parquet\ndef *./interim/b.parquet\n\n"
    assert espelho.ler_sha256sums(texto) == {"raw/a.parquet": "abc", "interim/b.parquet": "def"}


def test_ler_manifesto_fica_com_a_ultima_linha():
    texto = '{"file": "x", "rows": 1}\n{"file": "x", "rows": 2}\n'
    assert espelho.ler_manifesto(texto)["x"]["rows"] == 2


def test_download_verificado_e_manifesto(servidor):
    destino = servidor / "raw" / "a.parquet"
    manifesto = servidor / "raw" / "MANIFEST.jsonl"
    assert espelho.obter("raw/a.parquet", destino, manifesto)
    assert destino.read_bytes() == CONTEUDO
    assert not destino.with_name("a.parquet.part").exists()
    linha = json.loads(manifesto.read_text())
    assert linha["source"] == "Fonte X" and linha["rows"] == 7  # origem original preservada
    assert linha["file"] == "data/raw/a.parquet"
    assert linha["sha256"] == hashlib.sha256(CONTEUDO).hexdigest()
    assert linha["via"].endswith("/raw/a.parquet")


def test_hash_errado_nao_deixa_arquivo(servidor):
    destino = servidor / "raw" / "corrompido.parquet"
    assert not espelho.obter("raw/corrompido.parquet", destino)
    assert not destino.exists()
    assert not destino.with_name("corrompido.parquet.part").exists()


def test_arquivo_fora_do_sha256sums(servidor):
    assert not espelho.obter("raw/nao_listado.parquet", servidor / "x.parquet")


def test_arquivo_listado_mas_ausente_no_servidor(servidor):
    assert not espelho.obter("raw/sumiu.parquet", servidor / "sumiu.parquet")
    assert espelho.motivo_desligado() is None  # 404 não desliga o espelho


def test_senha_errada_desliga_sem_repetir(servidor, monkeypatch):
    monkeypatch.setenv("CECILIA_ESPELHO_SENHA", "errada")
    assert not espelho.obter("raw/a.parquet", servidor / "a.parquet")
    assert "401" in espelho.motivo_desligado()
    n = len(_Servidor.pedidos)
    assert not espelho.obter("raw/a.parquet", servidor / "a.parquet")
    assert len(_Servidor.pedidos) == n  # nenhuma nova tentativa com a senha errada


def test_sem_senha_nao_tenta(servidor, monkeypatch):
    monkeypatch.delenv("CECILIA_ESPELHO_SENHA")
    assert not espelho.obter("raw/a.parquet", servidor / "a.parquet")
    assert _Servidor.pedidos == []


def test_sem_espelho_nao_tenta(servidor, monkeypatch):
    monkeypatch.setenv("CECILIA_SEM_ESPELHO", "1")
    assert not espelho.obter("raw/a.parquet", servidor / "a.parquet")
    assert _Servidor.pedidos == []


def test_espelho_fora_do_ar(servidor, monkeypatch):
    monkeypatch.setenv("CECILIA_ESPELHO_URL", "http://127.0.0.1:9")  # porta sem servidor
    assert not espelho.obter("raw/a.parquet", servidor / "a.parquet")
    assert "inacessível" in espelho.motivo_desligado()


def test_senha_nunca_exposta(servidor, monkeypatch, capfd):
    manifesto = servidor / "MANIFEST.jsonl"
    espelho.obter("raw/a.parquet", servidor / "a.parquet", manifesto)
    espelho.obter("raw/corrompido.parquet", servidor / "c.parquet", manifesto)
    espelho.obter("raw/sumiu.parquet", servidor / "s.parquet", manifesto)
    monkeypatch.setenv("CECILIA_ESPELHO_SENHA", "errada")
    espelho.reiniciar()
    espelho.obter("raw/a.parquet", servidor / "b.parquet", manifesto)

    saida = capfd.readouterr()
    assert "SECRETA" not in saida.out + saida.err
    assert "SECRETA" not in manifesto.read_text()


def test_retoma_e_corrige_part_invalido(servidor):
    """Um .part que sobrou é retomado; se o servidor ignora o Range (200), recomeça do zero."""
    destino = servidor / "raw" / "a.parquet"
    destino.parent.mkdir(parents=True)
    destino.with_name("a.parquet.part").write_bytes(b"lixo de um download anterior")
    assert espelho.obter("raw/a.parquet", destino)
    assert destino.read_bytes() == CONTEUDO


def test_barra_mostra_velocidade(servidor, capfd):
    espelho.obter("raw/a.parquet", servidor / "a.parquet")
    err = capfd.readouterr().err
    assert "a.parquet" in err and "B/s" in err


def test_401_no_download_desliga(servidor, monkeypatch):
    espelho.sums()  # SHA256SUMS lido com a senha certa; o download em si recebe 401
    monkeypatch.setenv("CECILIA_ESPELHO_SENHA", "errada")
    destino = servidor / "a.parquet"
    assert not espelho.obter("raw/a.parquet", destino)
    assert "401" in espelho.motivo_desligado()
    assert not destino.exists()


# ------------------------------------------------------------------ integração com fetch_raw


def _publicar(raiz, rel: str, dados: bytes) -> None:
    (raiz / rel).parent.mkdir(parents=True, exist_ok=True)
    (raiz / rel).write_bytes(dados)
    with (raiz / "SHA256SUMS").open("a") as f:
        f.write(f"{hashlib.sha256(dados).hexdigest()}  {rel}\n")


@pytest.fixture
def fetch_raw_local(servidor, monkeypatch):
    """fetch_raw apontando para um data/raw temporário; consultas originais proibidas."""
    from cecilia.data_assembly import fetch_raw

    raw = servidor / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(fetch_raw, "ROOT", servidor.parent)
    monkeypatch.setattr(fetch_raw, "RAW", raw)
    monkeypatch.setattr(fetch_raw, "MANIFEST", raw / "MANIFEST.jsonl")

    def consulta_original(*a, **k):
        raise AssertionError("consultou a fonte original")

    monkeypatch.setattr(fetch_raw, "trail_ids", consulta_original)
    return fetch_raw, servidor.parent / "espelho"


def test_fetch_gaia_vem_do_espelho(fetch_raw_local):
    fetch_raw, raiz = fetch_raw_local
    for kind in ("source", "tmass"):
        _publicar(raiz, f"raw/gaia_dr3_trailA_{kind}.parquet", kind.encode() * 100)
    fetch_raw.fetch_gaia("A", 20_000, 1)  # trail_ids levantaria erro se fosse consultar
    assert (fetch_raw.RAW / "gaia_dr3_trailA_tmass.parquet").read_bytes() == b"tmass" * 100
    assert not (fetch_raw.RAW / "gaia").exists()
    linhas = fetch_raw.MANIFEST.read_text().splitlines()
    assert len(linhas) == 2 and all('"sha256"' in x for x in linhas)


def test_fetch_gaia_sem_espelho_consulta_original(fetch_raw_local, monkeypatch):
    fetch_raw, raiz = fetch_raw_local
    for kind in ("source", "tmass"):
        _publicar(raiz, f"raw/gaia_dr3_trailA_{kind}.parquet", kind.encode())
    monkeypatch.setenv("CECILIA_SEM_ESPELHO", "1")
    with pytest.raises(AssertionError, match="fonte original"):
        fetch_raw.fetch_gaia("A", 20_000, 1)


def test_fetch_gaia_finais_locais_sem_lotes_nao_refaz(fetch_raw_local, monkeypatch):
    fetch_raw, _ = fetch_raw_local
    monkeypatch.setenv("CECILIA_SEM_ESPELHO", "1")
    for kind in ("source", "tmass"):
        (fetch_raw.RAW / f"gaia_dr3_trailB_{kind}.parquet").write_bytes(b"x")
    fetch_raw.fetch_gaia("B", 20_000, 1)  # não chama trail_ids


def test_fetch_apokasc_vem_do_espelho(fetch_raw_local, monkeypatch):
    fetch_raw, raiz = fetch_raw_local
    monkeypatch.setattr(fetch_raw, "APOKASC_PARQUET", fetch_raw.RAW / "apokasc3_table4.parquet")
    _publicar(raiz, "raw/apokasc3_table4.parquet", b"apokasc")
    fetch_raw.fetch_apokasc()
    assert (fetch_raw.RAW / "apokasc3_table4.parquet").read_bytes() == b"apokasc"
