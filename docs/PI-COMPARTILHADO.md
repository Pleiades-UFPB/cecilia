# Raspberry Pi compartilhado (`pleiades-pi`)

Um Raspberry Pi 3B+ do grupo, acessível por SSH, com duas funções:

1. **Ambiente de trabalho comum:** cada pessoa tem sua conta e seu clone do `cecilia`, com o ambiente Python do projeto já instalado.
2. **Espelho dos dados:** uma cópia de `data/raw/` e `data/interim/` para quando o Gaia Archive ou o VizieR estiverem fora do ar.

O Pi tem 4 núcleos lentos e ~900 MB de RAM para todos. Ele serve para editar código, usar git, rodar testes e explorar dados pequenos. Treinar modelos ou processar as tabelas inteiras (milhões de linhas) continua sendo na máquina de cada um.

## Acesso

- Mande para o Arthur sua **chave SSH pública** (`~/.ssh/id_ed25519.pub`; se não tiver, crie com `ssh-keygen -t ed25519`). Login por senha é desativado.
- O acesso é pela internet, pelo endereço `pleiadesufpb.hopto.org`, porta SSH `2222`. Só funciona a partir de redes com IPv6 (a maioria das redes domésticas e móveis no Brasil tem).
- Para os comandos deste guia funcionarem como estão (`ssh SEU_USUARIO@pleiades-pi`), crie um apelido em `~/.ssh/config`:

  ```
  Host pleiades-pi
      HostName pleiadesufpb.hopto.org
      Port 2222
      User SEU_USUARIO
  ```

- **Os logins e os comandos executados ficam registrados** (não o que se digita dentro dos programas), por segurança. O aviso aparece ao entrar.
- O Pi **reinicia sozinho** depois de atualizações do sistema, só quando ninguém está conectado há 30 minutos. Programas deixados rodando depois de sair (tmux, nohup, Jupyter) que estão parados são encerrados nessa hora: salve seu trabalho. Se eles ainda estão calculando, o reinício espera terminarem.

## Seu clone

Fica em `~/cecilia`, já com o ambiente (`uv sync` feito). Use como em qualquer máquina:

```bash
cd ~/cecilia
git pull
uv run pytest
```

- `data/raw`, `data/interim` e `data/processed` apontam para o espelho (`/srv/cecilia/data`). São **só leitura**, de propósito: `raw/` nunca é editado e a partição de teste é gravada uma vez (`CLAUDE.md`). Quem regenera os dados é quem está no grupo `cecilia-data`.
- O primeiro `import` de cada biblioteca é lento no Pi (pandas ~5 s, shap ~20 s). É normal.
- **Push para o GitHub:** conecte com `ssh -A SEU_USUARIO@pleiades-pi`. O `-A` usa a chave do seu computador para o push, sem deixar chave nenhuma no Pi. O `fetch` usa HTTPS e não precisa de nada.
- Configure seu nome e e-mail no git uma vez: `git config --global user.name "..."` e `git config --global user.email "..."` (o do GitHub).

## Dados no seu computador

O espelho também serve para copiar os dados para a sua máquina, sem depender dos servidores originais. Da raiz do seu clone:

```bash
rsync -av --progress SEU_USUARIO@pleiades-pi:/srv/cecilia/data/raw/ data/raw/
rsync -av --progress SEU_USUARIO@pleiades-pi:/srv/cecilia/data/interim/ data/interim/
```

O `rsync` só transfere o que falta, então pode rodar de novo quando o espelho for atualizado. No Pi, `cecilia-mirror` mostra o que existe no espelho e `cecilia-mirror copy-help` repete estas instruções. Toda semana o Pi confere as somas de verificação dos arquivos e se os arquivos originais mudaram.

### Pelo navegador ou HTTP (sem conta no Pi)

O espelho também está disponível por HTTPS, só para leitura, em `https://pleiadesufpb.hopto.org/` (usuário `cecilia`; peça a senha ao Arthur). Como o SSH, só funciona a partir de redes com IPv6. Downloads interrompidos podem ser retomados:

```bash
wget -c --user=cecilia --ask-password https://pleiadesufpb.hopto.org/interim/trailA_lamost_gaia_2mass_200pc.parquet
```

Para baixar uma pasta inteira (aqui `interim/`; sem o `interim/` no fim, baixa o espelho todo), mantendo a estrutura de pastas e retomando o que tiver sido interrompido:

```bash
wget -r -np -nH -c -e robots=off --reject-regex '\?' -R "index.html*" \
     --user=cecilia --ask-password https://pleiadesufpb.hopto.org/interim/
```

O `--reject-regex '\?'` evita que o `wget` siga os links de ordenação da página. Os arquivos não vêm compactados de propósito: os Parquet já são comprimidos por dentro, e um `.zip` reduziria só ~10 % e impediria retomar o download.

Para conferir o que foi baixado, baixe também `SHA256SUMS` (da raiz do espelho) para a mesma pasta e rode `sha256sum -c --ignore-missing SHA256SUMS`.

### Ler direto do espelho no Python

Dá para abrir os Parquet do espelho sem baixar nada antes. Bom para explorar num notebook; o código em `src/` continua lendo de `data/`, local (regra do `CLAUDE.md`). Guarde a senha numa variável de ambiente, nunca no código:

```bash
export CECILIA_ESPELHO_SENHA='...'   # no seu ~/.bashrc ou ~/.zshrc, fora do repositório
```

```python
import base64, os

ESPELHO = "https://pleiadesufpb.hopto.org"
AUTH = (
    "Basic " + base64.b64encode(f"cecilia:{os.environ['CECILIA_ESPELHO_SENHA']}".encode()).decode()
)
```

**pandas** baixa o arquivo inteiro para a memória; use para os arquivos pequenos (os `_200pc`, `pleiades_region`, APOKASC):

```python
import pandas as pd

df = pd.read_parquet(
    f"{ESPELHO}/interim/trailB_apokasc_gaia_2mass_200pc.parquet",
    storage_options={"Authorization": AUTH},
)
```

**DuckDB** lê só as colunas e os trechos que a consulta usa; use para as tabelas grandes. A consulta abaixo, na tabela de 3,2 GB, lê só as 5 colunas que usa (de 124) e devolve as ~207 mil estrelas a menos de 200 pc; o tempo depende da sua conexão:

```python
import duckdb

con = duckdb.connect()
con.execute(
    f"CREATE SECRET espelho (TYPE http, EXTRA_HTTP_HEADERS MAP {{'Authorization': '{AUTH}'}})"
)
df = con.execute(f"""
    SELECT source_id, parallax, phot_g_mean_mag, bp_rp
    FROM '{ESPELHO}/interim/trailA_lamost_gaia_2mass.parquet'
    WHERE parallax > 5 AND parallax_over_error >= 10
""").df()
```

Na primeira vez, o DuckDB baixa sozinho a extensão `httpfs`. Se for usar a mesma tabela muitas vezes, baixe o arquivo (comandos acima): ler pela rede toda vez é mais lento.

O Pi consegue enviar uns 15 MB/s (no Pi 3B+ a rede e o pendrive dividem o mesmo barramento USB 2.0), mas pela internet o limite costuma ser a velocidade de upload da conexão onde ele está. Para atualizar uma cópia que você já tem, o `rsync` acima é melhor, porque só transfere o que mudou.

O espelho guarda o que os scripts do projeto produziram (`fetch_raw`, `clean_sentinels`, `build_interim`...). O manifesto em `data/README.md` continua sendo a fonte de verdade sobre a origem de cada arquivo.

## Editores

| Editor | Como | Memória no Pi |
|---|---|---|
| Neovim | `nvim` (configuração compartilhada já instalada) | baixa |
| Zed | *File → Open Remote → Connect New Server* → `ssh SEU_USUARIO@pleiades-pi`, abra `~/cecilia`. O Zed instala o servidor dele na sua conta na primeira vez | média (o servidor de linguagem Python roda no Pi) |
| JupyterLab | rode `cecilia-jupyter` no Pi e siga as instruções (túnel SSH; nada fica exposto na internet) | 100–200 MB enquanto aberto |
| Claude Code | instale na sua conta com o instalador oficial e entre com a sua conta | 200–400 MB por sessão |

**Boas práticas de memória:** feche o JupyterLab e o Claude Code quando terminar. Duas ou três dessas coisas abertas ao mesmo tempo já enchem a memória do Pi para todo mundo. `htop` mostra o uso atual.

## Para o mantenedor (Arthur)

- Criar conta: `sudo cecilia-add-member USUARIO "ssh-ed25519 AAAA..." --name "Nome" --email email@exemplo`. Com `--maintainer`, a pessoa também pode atualizar o espelho.
- Atualizar o espelho a partir de um clone com os dados novos: `rsync -rltO --chmod=D2775,F664 --exclude=.gitkeep --exclude=gaia/ --exclude=.duckdb_tmp/ data/raw/ pleiades-pi:/srv/cecilia/data/raw/` (idem para `interim/`; sem `-a`, para os arquivos ficarem no grupo `cecilia-data`; o `-O` evita o erro de não poder mudar a data das pastas, que são do root); depois, no Pi, `cecilia-mirror seal` para registrar as somas de verificação.
- Trocar a senha do acesso HTTPS: `sudo cecilia-http-password` no Pi. O acesso é servido pelo Caddy (`/etc/caddy/Caddyfile`), que renova o certificado sozinho.
- Senha errada pela internet: 20 tentativas em 1 h bloqueiam o endereço por 1 h nas portas 80/443 (fail2ban; o tempo dobra para quem reincide, até 1 semana). Ver: `sudo fail2ban-client status caddy-cecilia`; desbloquear: `sudo fail2ban-client set caddy-cecilia unbanip ENDERECO`. `sudo pi-watch http` mostra os pedidos ao espelho.
- Os scripts de administração do Pi não ficam neste repositório.
