"""Testes da etapa docs do fetch_raw, contra servidores HTTP locais (127.0.0.1), sem internet."""

from __future__ import annotations

import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from test_espelho import _publicar
from test_espelho import servidor as espelho_local  # noqa: F401 (fixture)

from cecilia.data_assembly import espelho, fetch_raw


class _Origem(SimpleHTTPRequestHandler):
    """Faz o papel do VizieR/arquivo Gaia: serve um diretório sem senha e conta os pedidos."""

    pedidos: list[str] = []

    def do_GET(self):  # noqa: N802 (nome exigido pelo http.server)
        self.pedidos.append(self.path)
        super().do_GET()

    def log_message(self, *args):
        pass


@pytest.fixture
def origem(tmp_path, monkeypatch):
    """Servidor de origem com um arquivo por item de DOCS; DOCS e data/raw apontam para tmp."""
    raiz = tmp_path / "origem"
    raiz.mkdir()
    _Origem.pedidos = []
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Origem, directory=str(raiz)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    docs = []
    for nome, _url, fonte, documenta in fetch_raw.DOCS:
        (raiz / nome).write_bytes(f"documentação de {nome}".encode())
        docs.append((nome, f"{base}/{nome}", fonte, documenta))
    monkeypatch.setattr(fetch_raw, "DOCS", tuple(docs))

    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(fetch_raw, "ROOT", tmp_path)
    monkeypatch.setattr(fetch_raw, "RAW", raw)
    monkeypatch.setattr(fetch_raw, "MANIFEST", raw / "MANIFEST.jsonl")
    yield raiz
    srv.shutdown()


@pytest.fixture
def sem_espelho(monkeypatch):
    monkeypatch.setenv("CECILIA_SEM_ESPELHO", "1")
    espelho.reiniciar()
    yield
    espelho.reiniciar()


def _docs_dir():
    return fetch_raw.RAW / "docs"


def test_baixa_todos_com_manifesto(origem, sem_espelho):
    assert fetch_raw.fetch_docs()
    for nome, *_ in fetch_raw.DOCS:
        assert (_docs_dir() / nome).read_bytes() == (origem / nome).read_bytes()
    linhas = [json.loads(x) for x in fetch_raw.MANIFEST.read_text().splitlines()]
    assert len(linhas) == len(fetch_raw.DOCS) == 8
    for linha, (nome, url, fonte, _) in zip(linhas, fetch_raw.DOCS, strict=True):
        assert linha["file"] == f"data/raw/docs/{nome}"
        assert linha["source"] == fonte and linha["query"] == url and linha["rows"] == 0


def test_segunda_execucao_nao_usa_a_rede(origem, sem_espelho):
    assert fetch_raw.fetch_docs()
    manifesto = fetch_raw.MANIFEST.read_text()
    n = len(_Origem.pedidos)
    assert fetch_raw.fetch_docs()
    assert len(_Origem.pedidos) == n
    assert fetch_raw.MANIFEST.read_text() == manifesto


def test_uma_fonte_fora_nao_derruba_as_outras(origem, sem_espelho):
    faltando = fetch_raw.DOCS[2][0]
    (origem / faltando).unlink()  # a origem passa a responder 404 para ele
    assert not fetch_raw.fetch_docs()
    presentes = sorted(p.name for p in _docs_dir().iterdir())
    assert presentes == sorted(d[0] for d in fetch_raw.DOCS if d[0] != faltando)  # sem .part
    assert len(fetch_raw.MANIFEST.read_text().splitlines()) == len(fetch_raw.DOCS) - 1


def test_cli_termina_com_erro_se_faltar_documento(origem, sem_espelho, monkeypatch):
    (origem / fetch_raw.DOCS[0][0]).unlink()
    monkeypatch.setattr("sys.argv", ["fetch_raw", "docs", "--fonte-original"])
    with pytest.raises(SystemExit) as saida:
        fetch_raw.main()
    assert saida.value.code not in (0, None)


def test_documento_vem_do_espelho_primeiro(origem, espelho_local):  # noqa: F811 (fixture)
    # espelho_local (de test_espelho.py) liga um espelho em tmp_path/espelho, com o mesmo
    # tmp_path do `origem`; publica nele um dos documentos.
    nome = fetch_raw.DOCS[1][0]
    _publicar(espelho_local.parent / "espelho", f"raw/docs/{nome}", b"copia do espelho")

    assert fetch_raw.fetch_docs()
    assert (_docs_dir() / nome).read_bytes() == b"copia do espelho"
    assert f"/{nome}" not in _Origem.pedidos  # a fonte original não foi consultada para ele
    assert len(_Origem.pedidos) == len(fetch_raw.DOCS) - 1  # os outros vieram da origem
    linhas = [json.loads(x) for x in fetch_raw.MANIFEST.read_text().splitlines()]
    do_espelho = [x for x in linhas if x["file"] == f"data/raw/docs/{nome}"]
    assert len(do_espelho) == 1 and "sha256" in do_espelho[0] and "via" in do_espelho[0]
