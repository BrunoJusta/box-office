# Box office por filme

Página estática: um `index.html` e dois ficheiros de dados. Não tem build nem dependências.

## Ficheiros

- `index.html`: a página (HTML, CSS e JavaScript no mesmo ficheiro). Não precisa de ser alterada nas atualizações.
- `films.csv`: uma linha por filme e período.
- `market.csv`: totais das salas por período.

## Publicar no Vercel

1. Cria um repositório no GitHub e põe lá os três ficheiros na raiz.
2. No Vercel, importa o repositório. Framework: "Other". Sem comando de build, pasta de saída: a raiz.
3. Cada commit no ramo principal volta a publicar o site.

## Atualizar à segunda

Substitui `films.csv` e `market.csv` e faz commit. A página lê os dois ficheiros ao abrir, sem cache.

## Formato dos dados

CSV separado por ponto e vírgula, com cabeçalho, sem aspas, em UTF-8.

`films.csv`: `id;country;period;period_label;title;gross;admissions;adm_est;cum_gross;cum_admissions;change_pct;release;distributor;film;alt;view`

`market.csv`: `id;country;period;period_label;gross;admissions;adm_est;view`

- `country`: `PT`, `US` ou `WW` (mundo, só receita anual). `period`: `week`, `month` ou `year`.
- `period_label`: texto mostrado, sem travessões (`4 a 6 dez 2026`, `nov 2026`, `2026 até 6 dez`).
- `gross`: euros em Portugal, dólares nos EUA, número inteiro. Vazio quando a fonte não publica.
- `adm_est`: `1` quando os espectadores são estimativa (EUA: receita a dividir por 11,96).
- `title`: título em inglês, exceto em produções portuguesas. `alt`: título português, usado só na pesquisa.
- `film`: chave comum ao mesmo filme nos dois países.
- `view`: identificador do período, igual nos dois ficheiros (`us-week-4-a-6-dez-2026`).

## Endereços diretos

Os filtros ficam no endereço, por isso podes partilhar uma vista ou uma pesquisa:
`?view=us-year-2026-ate-6-dez`, `?q=aranha`, `?metric=gross`, `?page=films`, `?scope=cum`.

## Local

`python3 -m http.server` na pasta e abre `http://localhost:8000`. Abrir o ficheiro com duplo clique não funciona, porque o browser não deixa ler os CSV a partir de `file://`.

## Atualização automática

O ficheiro `.github/workflows/update.yml` corre `scripts/update.py` às segundas, terças e quintas (07:17 UTC) e grava `films.csv`, `market.csv`, `titles.json` e `data/us_charts.json` quando há dados novos. Também se pode correr à mão no separador Actions do GitHub, em "Atualizar box office", com "Run workflow".

- EUA: the-numbers.com. Todos os fins de semana do ano (50 filmes cada), o top 100 do ano e os meses. Um mês é a soma das semanas de sexta a quinta cujo meio cai nesse mês. O total anual das salas é a soma dessas semanas mais o último fim de semana.
- Mundo: top 100 mundial do ano, da mesma fonte.
- Portugal: ficheiro de rankings do ICA, encontrado em ica-ip.pt/pt/downloads/box-office. Todos os fins de semana do ano (40 filmes cada), o top 40 do ano e os meses. Um mês é a soma das semanas de quinta a quarta que o ICA atribui a esse mês; por filme só entram os 20 primeiros de cada semana.
- `titles.json` guarda a correspondência entre o título português e o título mostrado. Para corrigir um título, muda o campo `title` dessa entrada e apaga o campo `auto`; a correção passa a valer nas atualizações seguintes.
- `data/us_charts.json` é a cache das tabelas semanais dos EUA, para não voltar a pedir o ano inteiro em cada execução.

## Instalar no telemóvel

O site tem `manifest.webmanifest` e ícones (`favicon.svg`, `apple-touch-icon.png`, `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`). No iPhone: Safari, Partilhar, "Adicionar ao ecrã principal". No Android: Chrome, menu, "Instalar app".

## Como o site é feito

As regras de design (cores, tipografia, componentes, filtros) estão em [DESIGN.md](DESIGN.md). Qualquer alteração visual segue esse documento.

- `site/page.html` é a página (HTML, CSS e JavaScript). `python scripts/build.py` gera o `index.html` a partir dela. Não editar o `index.html` à mão.
- `scripts/update.py` vai buscar os dados e é corrido pela GitHub Action.
- `films.csv` e `market.csv` têm o ano mais recente. Quando o ano muda, o anterior passa para `films-AAAA.csv` e `market-AAAA.csv`, e `years.json` lista os anos disponíveis. O site mostra um filtro de ano quando há mais de um.
- Em janeiro, a atualização fecha primeiro o ano anterior (últimas semanas e totais finais) e só depois trata do ano novo.
