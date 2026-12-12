# Design system do Box Office

Este documento é a referência de design do site. Qualquer alteração visual segue o que está aqui. Se uma alteração precisar de fugir a uma regra, muda-se primeiro este documento, no mesmo pull request, e só depois o site.

O código de tudo o que aqui se descreve está em `site/page.html`. Os tokens de cor e as fontes entram em `scripts/build.py`.

## 1. Direção

- **Produto:** números de bilheteira por filme, em Portugal, nos EUA e no mundo, para quem gosta de cinema e quer ver depressa quem está à frente.
- **Carácter:** exato, calmo, um pouco de cartaz de cinema.
- **Mundo:** sala escura, bilhete, cartaz. Por isso há um tema escuro a sério e os cartazes são a principal fonte de cor.
- **Onde vai a cor:** nos cartazes dos filmes e no cartão do primeiro lugar, em lima. Tudo o resto é neutro.
- **Assinatura:** o cartão lima do primeiro lugar. Aparece uma vez por página, no elemento que lidera.

Regra geral: a estrutura fica quieta (fundos, botões, bordas e navegação em neutros) e a riqueza vai para um ou dois sítios por ecrã.

## 2. Cor

### Tokens

| Token | Claro | Escuro | Uso |
| --- | --- | --- | --- |
| `--ink` | `#18181b` | `#f4f4f5` | Texto principal |
| `--mut` | `#62626a` | `#a1a1aa` | Texto secundário, legendas, ícones |
| `--color-bg` | `#f4f4f5` | `#0e0e10` | Fundo da página |
| `--chip` | `#ffffff` | `#242428` | Superfície elevada: cartões, botões, menus |
| `--card` | tinta a 5 % | tinta a 5 % | Superfície rebaixada: grupos, seletores, blocos sem cartaz |
| `--line` | tinta a 8 % | branco a 10 % | Linhas finas e separadores |
| `--lime` | `#d8f23a` | `#d8f23a` | Primeiro lugar |
| laranja | `#e2580f` | `#e2580f` | Cartão "Todos os filmes" do Ranking |
| `--good` | `#5a7d00` | `#d8f23a` | Subida face ao período anterior |
| `--bad` | `#c2410c` | `#ff8a4c` | Descida face ao período anterior |
| `--bar` | `#b4b4bb` | `#5a5a62` | Barras de gráfico |

### Regras

- Um só acento por ecrã: o lima. Marca quem lidera e mais nada.
- Texto sobre lima ou laranja é sempre `#18181b`, nos dois temas.
- Verde e vermelho só carregam significado (subida e descida). Nunca decoram.
- Sem gradientes entre cores, sem brilhos, sem sombras coloridas, sem texto em gradiente.
- Os gráficos são neutros (`--bar`), com o elemento em foco em lima.
- Os dois temas usam os mesmos tokens através de `light-dark()`. Nenhum componente define cores próprias por tema.

## 3. Tipografia

- **Títulos e números:** Bricolage Grotesque, peso 500, espaçamento entre letras à volta de -0,03 em.
- **Interface e texto:** Geist, pesos 400 e 500. O 600 fica para ênfase rara.
- Tamanhos de texto: 12 px (legendas), 13 px (botões, metadados), 14 px (base), 15 px (nomes em cartões e menus).
- Tamanhos de destaque: 20 px (título de secção), 24 a 34 px (número de cartão), 44 a 52 px (número do primeiro lugar), `clamp(28px, 6cqi, 40px)` (título de página).
- A hierarquia faz-se com tamanho e cor, não com peso.
- Números com `font-variant-numeric: tabular-nums` sempre que estão em coluna ou mudam com um filtro.
- Só maiúscula inicial. Nada de etiquetas em maiúsculas com letras afastadas.
- Sem itálico para ênfase.

## 4. Espaço, forma e sombra

- Tudo em múltiplos de 4 px. Ajustes de 2 px só dentro de controlos pequenos.
- Entre secções: 20 px. Entre cartões: 10 px no telemóvel, 14 px no computador. Dentro de um cartão: 14 a 18 px.
- Raios: 999 px (botões, seletores, pesquisa), 22 px (cartões), 28 px (blocos grandes), 24 px (folhas e menus), 12 a 14 px (cartazes e itens de menu), 7 a 8 px (miniaturas).
- Duas sombras, ambas neutras: `--sh` para superfícies `--chip`, e uma maior para folhas e menus. Cartões em lima ou laranja não têm sombra.
- A largura adapta-se com container queries no elemento `.bo`: 520 px e 760 px. A exceção são as folhas e os menus, que mudam de posição aos 700 px de janela.

## 5. Ícones

- Um só conjunto, de linha, guardado no sprite dentro de `site/page.html`. Usa-se com `icon('nome')`.
- Disponíveis: `sort`, `year`, `month`, `week`, `users`, `banknote`, `ticket`, `popcorn`, `film`, `trophy`, `search`, `info`, `chev`, `arrowdown`, `up`, `down`, `left`, `right`, `x`.
- Tamanhos: 18 px por defeito, 16 px dentro de botões, 14 px para a seta de abrir menu.
- O ícone toma a cor do texto a que pertence, normalmente `--mut`. Nunca tem cor própria.
- Sem emoji na interface.
- Significados fixos: `users` = espectadores, `banknote` = receita, `year` = ano ou data, `film` = filme ou estreia, `sort` = ordenação.
- Um número de espectadores leva sempre o ícone `users` antes. Um valor em dinheiro não leva ícone, porque o símbolo da moeda já diz o que é. O `banknote` fica para opções de menu.

## 6. Filtros e ordenação (regra)

Todos os filtros e todas as ordenações do site seguem o mesmo padrão.

1. **Um menu por dimensão.** Ordenar é um menu, o ano é outro, o período é outro. Não se misturam duas dimensões no mesmo controlo.
2. **O botão mostra ícone, nome do filtro e escolha atual.** Por exemplo: ícone de calendário, "Estreia", "Todos os anos", seta. Na ordenação o nome do filtro dispensa-se, porque o ícone e a escolha chegam.
3. **Cada opção do menu tem ícone.** A opção escolhida fica com fundo `--card` e peso 500.
4. **O menu tem um título pequeno** que diz o que se está a escolher ("Ordenar por", "Ano de estreia").
5. **Todos os filtros de uma página ficam juntos numa fila,** por cima do conteúdo que filtram, com 8 px entre eles. A ordenação vem primeiro.
6. **No telemóvel o menu abre como folha em baixo.** No computador abre por baixo do botão.
7. **A escolha fica no endereço,** para a ligação poder ser partilhada. O valor por defeito não aparece no endereço.
8. **Por defeito mostra-se tudo,** ordenado do maior para o menor.
9. **A legenda por cima da lista diz quantos resultados há e que número se está a ver** ("45 filmes · receita mundial").
10. **Quando o filtro não devolve nada,** a mensagem diz porquê e como sair ("Experimenta escolher Todos").

Componentes: `.bo-fctl` (fila), `.bo-dd` (botão), `.bo-ddm` (menu), `.bo-mitem` (opção).

Ficam fora desta regra a navegação entre páginas (Ranking, Filmes, Mais), a pesquisa e as setas de anterior e seguinte.

### Por alinhar

Estes controlos são anteriores à regra e ainda usam botões em fila ou seletores:

- Ranking: país, período e ano na barra do topo.
- Distribuidoras: "No ano" e "No fim de semana".
- Desde 2004: medida do gráfico (Espectadores, Receita, Preço médio, Quota nacional).

## 7. Componentes

### Cartão de destaque (`.bo-hl`)

Etiqueta pequena, número grande, uma linha de contexto. É só números e texto: sem barras, sem minigráficos, sem ícones a encher. O primeiro de cada grupo (`.bo-hl-first`) é lima.

### Linha do ranking (`.bo-rowbtn`)

Posição, cartaz pequeno, título, variação e os dois números: espectadores em destaque, com o ícone `users`, e a receita por baixo, em `--mut`. Toda a linha abre a página do filme.

### Cartaz na galeria (`.bo-frow`)

Cartaz 2:3, título até duas linhas, um número em `--mut`. O número acompanha a ordenação escolhida. Sem cartaz, fica um bloco `--card` com o título.

### Cartão de distribuidora (`.bo-dc`)

Logótipo ou iniciais, nome, site, quota em grande, espectadores e filme mais visto.

### Seletor (`.bo-toggle`)

Grupo de botões em cápsula. Serve para a navegação entre páginas. Para filtros usa-se o menu da secção 6.

### Botões

- `.bo-pillbtn`: ação secundária em cápsula, 40 px de altura ("Mostrar todos os filmes").
- `.bo-round`: botão redondo só com ícone. Leva sempre `aria-label`.

### Folha (`.bo-about`) e menu (`.bo-cal`, `.bo-menu`)

Superfície `--chip`, raio 24 px. Em baixo no telemóvel, ancorada ou centrada no computador. Fecha ao tocar fora.

### Rodapé (`.bo-foot`)

Linha fina, marca à esquerda, "Sobre os dados" à direita, e uma linha pequena com a data da atualização e as fontes.

## 8. Movimento

- Só se animam `transform` e `opacity`.
- Curva: `cubic-bezier(0.23, 1, 0.32, 1)`.
- Durações: 140 ms (toque em botão), 180 ms (menus), 220 ms (folhas), 260 ms (entrada de linhas).
- Botões encolhem para `scale(0.97)` ao toque.
- Nada entra a partir de `scale(0)`.
- Tudo dentro de `prefers-reduced-motion: no-preference`.

## 9. Texto

- Português de Portugal.
- Títulos originais dos filmes.
- Sem travessão longo.
- Sem pontos de exclamação e sem palavras de entusiasmo.
- Títulos, etiquetas, botões e legendas não levam ponto final. Só parágrafos com mais de uma frase.
- Uma variação diz sempre com o que compara.

## 10. Números e datas

- Espectadores e receita mostram-se juntos, nunca em vistas alternadas. Os espectadores são o número principal e a receita o secundário. Onde só há receita, ela é o número principal.
- Formato `pt-PT`: vírgula decimal e espaço nos milhares.
- Abreviaturas: "mil", "M" e "mM".
- Percentagens com espaço antes do sinal: "33,7 %".
- Valor em falta: "n/d".
- Valor estimado: sinal ≈ antes do número.
- Datas: "11 dez 2026". Intervalos: "3 a 6 dez 2026".
- Moeda depois do número: "853 020 €", "2,5 mM US$".

## 11. Acessibilidade

- Foco visível em tudo o que recebe foco: contorno de 2 px em `--ink`.
- Controlos novos têm pelo menos 40 px de altura. Alguns anteriores têm 34 a 38 px e devem subir quando forem mexidos.
- Botões só com ícone têm `aria-label`.
- Estado de seletores com `aria-pressed`. Opções de menu com `role='menuitemradio'` e `aria-checked`.
- Imagens decorativas com `alt` vazio. O título do filme está sempre em texto ao lado.
- A navegação e os filtros ficam no endereço e sobrevivem a recarregar a página.

## 12. Antes de abrir um pull request

- [ ] Um só acento lima por ecrã
- [ ] Filtros e ordenações seguem a secção 6
- [ ] Tamanhos, raios e espaços vêm deste documento
- [ ] Funciona a 390 px e a 1280 px, em claro e em escuro
- [ ] Sem scroll horizontal
- [ ] Textos seguem as secções 9 e 10
- [ ] Editou-se `site/page.html` e correu-se `python scripts/build.py`, sem mexer no `index.html` à mão
