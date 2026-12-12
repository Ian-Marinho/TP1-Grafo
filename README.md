# TP Grafos 2026/2: biblioteca de grafos e rede de colaboração no GitHub

**Pontifícia Universidade Católica de Minas Gerais**
Teoria de Grafos e Computabilidade · Prof. Gabriel Fonseca · 2026/2

## Integrantes

| Nome | Responsabilidades |
|---|---|
| Diego Rodrigo Marinho Silva | Coleta e extração dos dados do GitHub |
| Ian Vinicius Marinho Malta | Implementação dos algoritmos (PageRank e Label Propagation) sem bibliotecas prontas e visualizações |
| João Alvaro Rodrigues Araujo | Redação do artigo |
| João Gabriel de Melo Neves | Redação do artigo |

- **Etapa 1:** biblioteca em Python puro (sem NetworkX ou similares) para
  grafos **simples e direcionados**, com duas representações e a mesma API
  pública.
- **Etapa 2:** coleta das interações do repositório
  [boykopovar/AnyPS5](https://github.com/boykopovar/AnyPS5) entre 01/10/2026 e
  30/11/2026 (seção [Etapa 2](#etapa-2-coleta-dos-dados-do-github)),
  construção dos grafos e análise utilizando PageRank e Label Propagation.

## Requisitos

- Python 3.10 ou superior
- A biblioteca de grafos, a coleta, os algoritmos, o menu e os testes usam
  apenas a biblioteca padrão do Python (os testes usam `unittest`).
- `matplotlib` é necessário somente para gerar os gráficos
  (`gerar_graficos.py`):
  ```bash
  pip install matplotlib
  ```
- [Gephi](https://gephi.org) (opcional) para abrir os arquivos `.gexf` e os
  projetos `.gephi` das visualizações.

## Estrutura

```
grafos/
  exceptions.py              hierarquia de exceções (GraphError e subclasses)
  abstract_graph.py          AbstractGraph: API comum e tudo que não depende da representação
  adjacency_matrix_graph.py  AdjacencyMatrixGraph: matriz n x n de pesos
  adjacency_list_graph.py    AdjacencyListGraph: dicionários de sucessores e predecessores
tests/test_graphs.py         testes unitários e de equivalência entre representações
demo.py                      programa de demonstração de toda a API

coleta/
  config.py                  repositório, período, pesos, leitura do .env
  cliente.py                 cliente GraphQL (limites, erros, novas tentativas)
  coletor.py                 janelas de busca, paginação, gravação e retomada
  transformar.py             regras de modelagem: itens brutos -> interações
tests/test_coleta.py         testes da coleta com a API simulada
coletar.py                   linha de comando da coleta

analise/
  construcao.py              monta os 4 grafos com a biblioteca e exporta
  pagerank.py                ranking de importância dos usuários
  label_propagation.py       identificação de comunidades de usuários
tests/test_construcao.py     testes da construção dos grafos
tests/test_algoritmos.py     testes unitários dos dois algoritmos
construir_grafos.py          linha de comando da construção
executar_analise.py          execução dos algoritmos nos quatro grafos
menu.py                      aplicação de demonstração (menu interativo)

validar_comunidades.py       estabilidade das comunidades com várias sementes
avaliar_modularidade.py      modularidade das comunidades encontradas
comparar_participacao.py     correlação entre PageRank e volume de participação
gerar_graficos.py            gráficos dos resultados (usa matplotlib)

dados/grafos/                grafos em GEXF e mapa índice -> login
dados/brutos/                dados brutos (JSON Lines compactado) e estado.json
dados/interacoes.json        interações prontas para montar os grafos
dados/resultados/            resultados dos algoritmos em CSV e grafos em GEXF
dados/validacao/             estabilidade, modularidade e correlações em CSV
dados/figuras/               gráficos em PNG
saidas/                      saídas de terminal registradas das execuções
visualizacaoGephi/           imagens das redes e projetos do Gephi
```

## Como executar

Na raiz do projeto:

```bash
python demo.py                 # demonstração; gera saida/demo_*.gexf
python -m unittest -v          # testes
python construir_grafos.py     # construção dos quatro grafos
python executar_analise.py     # execução dos dois algoritmos
python menu.py                 # aplicação de demonstração (menu interativo)
```

Validação dos resultados e gráficos, nesta ordem:

```bash
python validar_comunidades.py      # estabilidade das comunidades (10 sementes)
python avaliar_modularidade.py     # modularidade das comunidades
python comparar_participacao.py    # PageRank x volume de participação
python gerar_graficos.py           # gráficos em dados/figuras (requer matplotlib)
```

Para executar somente os testes dos algoritmos:

```bash
python -m unittest discover -s tests -p "test_algoritmos.py" -v
```

Os arquivos `.gexf` abrem diretamente no Gephi (File → Open), como grafo dirigido.

## Uso

```python
from grafos import AdjacencyListGraph

g = AdjacencyListGraph(4)        # vértices 0..3
g.addEdge(0, 1)
g.setEdgeWeight(0, 1, 2.0)
g.setVertexLabel(0, "octocat")   # opcional: rótulo exportado ao Gephi
g.exportToGEPHI("rede.gexf")
```

## Decisões de implementação

**Arquitetura.** `AbstractGraph` concentra validação, contador de arestas,
pesos e rótulos de vértices, e todos os métodos derivados (`isSuccessor`,
`isPredecessor`, `isDivergent`, `isConvergent`, `isIncident`, `isConnected`,
`isEmptyGraph`, `isCompleteGraph`, `exportToGEPHI`). As classes concretas só
implementam os métodos protegidos de armazenamento (`_has_edge`,
`_insert_edge`, `_delete_edge`, `_get_edge_weight`, `_set_edge_weight`,
`_successors`, `_predecessors`) e os graus. Assim, validação e contagem
acontecem em um único lugar e o comportamento externo é o mesmo nas duas.

**Representações.**

| | Matriz | Lista |
|---|---|---|
| Armazenamento | `matrix[u][v]` = peso, ou `None` se não há aresta | `out[u] = {v: peso}` e `in[v] = {u}` |
| `hasEdge` | O(1) | O(1) |
| Grau de entrada / saída | O(n) | O(1) |
| Espaço | O(n²) | O(n + m) |

Na matriz, o peso fica na própria célula, conforme o enunciado. Usamos `None`
(e não 0) para marcar ausência, então peso 0 é um peso válido. Na lista, os
predecessores ficam guardados à parte para que grau de entrada e
conectividade fraca não precisem varrer o grafo.

**Nomes.** Os métodos públicos mantêm os nomes do enunciado em camelCase
(`addEdge`, `getVertexInDegree`…), ainda que fuja da PEP 8, para preservar a
API exigida.

**Valores iniciais.**
- Peso de vértice: `0.0` (`DEFAULT_VERTEX_WEIGHT`).
- Peso de aresta: `1.0` no momento da inserção (`DEFAULT_EDGE_WEIGHT`), para
  que um grafo sem ponderação explícita conte cada aresta uma vez.
- Pesos aceitam `int` ou `float` e são guardados como `float`. `bool`, texto,
  `NaN` e infinito são rejeitados.

**Regras da API.**
- `addEdge(u, v)` é idempotente: se a aresta já existe, nada muda (nem o peso).
  Remover e inserir de novo volta ao peso padrão.
- `addEdge(u, u)` lança `SelfLoopError`.
- `isDivergent` / `isConvergent` exigem **duas arestas existentes e
  distintas** com mesma origem / mesmo destino. Se alguma não existir,
  retornam `False` (índices inválidos continuam lançando exceção).
- `isIncident(u, v, x)` retorna `True` só se a aresta `(u, v)` existe e
  `x ∈ {u, v}`.
- `isConnected` testa **conectividade fraca** com BFS a partir do vértice 0,
  usando sucessores e predecessores.
- `isCompleteGraph` compara o número de arestas com `n(n − 1)`. Como não há
  laços nem arestas múltiplas, isso equivale a ter `(u, v)` e `(v, u)` para
  todo par distinto. Um grafo de 1 vértice é completo, conexo e vazio.
- O construtor exige `numVertices >= 1` (`ValueError`) e inteiro (`TypeError`).

**Exceções** (todas herdam de `GraphError`):

| Exceção | Quando | Também é |
|---|---|---|
| `InvalidVertexError` | índice fora de `[0, n−1]` ou não inteiro | `IndexError` |
| `SelfLoopError` | `addEdge(u, u)` | `ValueError` |
| `EdgeNotFoundError` | `removeEdge`, `getEdgeWeight`, `setEdgeWeight` em aresta inexistente | `KeyError` |
| `InvalidWeightError` | peso não real ou não finito | `ValueError` |

**Exportação.** `exportToGEPHI(path)` gera GEXF 1.3 com
`defaultedgetype="directed"`, peso de aresta no atributo nativo `weight` e
peso de vértice como atributo de nó `weight`. O rótulo de cada nó é o definido
com `setVertexLabel` ou, se nenhum foi definido, o próprio índice.

**Extras para a Etapa 2** (não substituem a API obrigatória):
`getSuccessors(u)`, `getPredecessors(u)`, `edges()` (itera `(u, v, peso)`),
`setVertexLabel(v, label)` e `getVertexLabel(v)`.

## Testes

`tests/test_graphs.py` define os casos uma vez (`GraphContract`) e os executa
para as duas classes. Ele cobre resultados esperados, casos-limite (1 vértice,
idempotência, peso zero, reinserção) e todas as exceções. `EquivalenceTest`
aplica 30 sequências aleatórias de 200 operações às duas representações e
verifica que retornos, exceções e estado final são idênticos. A suíte completa do projeto foi executada, totalizando 105 testes unitários aprovados, sem erros ou falhas.

---

## Etapa 2: coleta dos dados do GitHub

### Repositório e período

- **Repositório:** `boykopovar/AnyPS5`, ferramenta em C++ que converte
  executáveis de PS5 para Linux e Windows. Criado em 03/08/2026, tinha mais de
  63 mil estrelas, 26 mil PRs e 1,8 mil issues em 03/12/2026, com centenas de
  colaboradores.
- **Período:** de 01/10/2026 00:00:00 a 30/11/2026 23:59:59, em **UTC**. Um
  evento entra na análise se a data dele estiver no período, mesmo que a issue
  ou o PR tenha sido criado antes.

### Como reproduzir a coleta

1. Gere um token clássico no GitHub sem marcar nenhum escopo:
   *Settings → Developer settings → Personal access tokens → Tokens (classic)*.
2. Copie `.env.example` para `.env` e cole o token:
   ```
   GITHUB_TOKEN=ghp_...
   ```
   O `.env` está no `.gitignore` e nunca deve ser versionado.
3. Na raiz do projeto:
   ```bash
   python coletar.py --verificar   # 2 requisições: confere token e consultas
   python coletar.py               # coleta completa + transformação
   ```
   A coleta pode levar algumas horas. Se for interrompida (queda de rede,
   Ctrl+C), rode o mesmo comando de novo: as janelas já concluídas são
   puladas. Se a API devolver muitos erros 502, use `--pagina 10`.
4. Para mudar uma regra sem coletar de novo:
   ```bash
   python coletar.py --so-transformar
   ```

Quem só vai montar os grafos ou rodar os algoritmos não precisa de token: usa
os arquivos já salvos em `dados/`.

### Como a coleta funciona

- **API GraphQL.** Cada consulta traz uma página de issues e PRs já com os
  comentários, fechamentos, revisões e o autor do merge. Conexões aninhadas
  com mais de 100 itens são completadas com consultas adicionais.
- **Janelas de busca.** A busca do GitHub devolve no máximo 1.000 resultados.
  A coleta busca itens com `updated:>=01/10/2026` e `created:<=30/11/2026`
  (todo item com evento no período foi atualizado depois do início) e divide o
  intervalo de criação ao meio até cada janela caber nesse limite.
- **Limites da API.** O cliente lê os pontos restantes de cada resposta e
  espera até a renovação quando eles acabam. Também respeita `Retry-After` no
  limite secundário (HTTP 403/429), repete erros 5xx e falhas de rede com
  espera crescente e reduz o tamanho da página se o servidor continuar
  sobrecarregado. Token inválido (401) interrompe a coleta com mensagem clara.
- **Armazenamento.** Cada janela concluída é gravada em
  `dados/brutos/janela_<início>.jsonl.gz` e registrada em
  `dados/brutos/estado.json`. Os arquivos guardam os itens reduzidos aos campos
  usados na modelagem, antes de qualquer filtro, para que as regras possam ser
  revistas sem nova coleta.

### Regras de modelagem

Vértice: usuário do GitHub, identificado pelo login. Aresta `(u, v)`: `u`
agiu sobre uma issue ou PR aberto por `v`.

| Rede | Interação | Aresta | Peso |
|---|---|---|---|
| Discussões | `u` comenta em issue ou na conversa de PR aberto por `v` | `(u, v)` | 2 por comentário |
| Gerenciamento de issues | `u` fecha issue aberta por `v` | `(u, v)` | 3 por fechamento |
| Revisão e integração | `u` revisa PR aberto por `v` | `(u, v)` | 4, uma vez por par (revisor, PR) |
| Revisão e integração | `u` faz merge de PR aberto por `v` | `(u, v)` | 5 por merge |

Interações repetidas no mesmo par ordenado somam seus pesos em uma única
aresta. O grafo consolidado soma os pesos das três redes.

**Casos especiais**

- **Interação consigo mesmo:** descartada (o grafo não admite laços).
- **Bots:** contas com tipo `Bot` na API ou login terminado em `[bot]` são
  descartadas, junto com as interações em itens abertos por elas. Bots
  registrados como usuário comum podem ser listados em
  `BOTS_EXTRAS` (`coleta/config.py`).
- **Contas excluídas** (autor `null`, exibido como "ghost"): evento descartado.
- **Revisões:** só a primeira revisão enviada no período conta para cada par
  (revisor, PR), seja aprovação, pedido de mudança ou comentário. Revisões
  pendentes (não enviadas) são ignoradas. Comentários feitos dentro de uma
  revisão fazem parte dela e não contam como discussão.
- **Vários participantes:** o comentário aponta só para o autor do item. As
  issues do GitHub não têm respostas encadeadas, então não há como saber a
  quem cada comentário responde. Menções com @ e coautores são ignorados.
- **Issue fechada por PR** ("fixes #123"): o autor do fechamento é quem fez o
  merge, conforme registrado pelo GitHub.
- **Issue reaberta e fechada de novo:** cada fechamento no período conta.
- **Aberturas:** abrir issue ou PR não gera aresta. O número de issues e PRs
  que cada usuário abriu no período vira **peso do vértice**, separando volume
  de participação de importância estrutural.

### Arquivo `dados/interacoes.json`

```json
{
  "periodo": {"inicio": "...", "fim": "..."},
  "pesos": {"comentario": 2.0, "fechamento": 3.0, "revisao": 4.0, "merge": 5.0},
  "interacoes": [
    {"id": "...", "tipo": "comentario", "rede": "discussoes",
     "origem": "bia", "destino": "ana", "peso": 2.0,
     "item": "issue#123", "data": "2026-10-15T12:00:00Z"}
  ],
  "aberturas": {"ana": {"issues": 2, "prs": 1}},
  "descartes": {"bot": 0, "conta_excluida": 0, "auto_interacao": 0,
                "fora_do_periodo": 0, "revisao_repetida": 0, "repetido": 0}
}
```

A contagem de `descartes` vai para o relatório, na seção de coleta e
modelagem.

### Testes da coleta

`tests/test_coleta.py` não acessa a rede. Ele simula a API para testar:
- novas tentativas, limites e erros do cliente;
- divisão em janelas sem sobreposição;
- paginação de conexões aninhadas;
- retomada da coleta e redução de página;
- cada regra de modelagem.

## Construção dos grafos

```bash
python construir_grafos.py                        # lista de adjacência (padrão)
python construir_grafos.py --representacao matriz # mesma saída, com matriz
```

O programa lê `dados/interacoes.json`, monta os quatro grafos com
`AdjacencyListGraph` (ou `AdjacencyMatrixGraph`) e mostra vértices, vértices
ativos, arestas, peso total e conectividade fraca de cada um. Ele gera em
`dados/grafos/`:

- `discussoes.gexf`, `issues.gexf`, `revisao.gexf` e `consolidado.gexf`,
  dirigidos, com o login como rótulo, o peso das arestas e o número de
  aberturas como peso do vértice;
- `usuarios.csv`: a correspondência entre índice e login.

Todos os grafos usam o mesmo índice para o mesmo login, em ordem alfabética.
Os vértices são os usuários que aparecem em pelo menos uma interação válida.
Quem só abriu issues ou PRs, sem interagir com ninguém, não vira vértice. As
arestas são inseridas pela API da biblioteca: `addEdge` na primeira interação
do par e `setEdgeWeight` para somar as seguintes.

A matriz de adjacência ocupa memória proporcional a n². Com alguns milhares
de usuários isso é viável, mas a lista é bem mais leve.

## Algoritmos de análise

Foram implementados dois algoritmos da literatura utilizando a biblioteca
de grafos desenvolvida na Etapa 1, sem o uso de NetworkX ou bibliotecas
externas de grafos.

### PageRank

Arquivo: `analise/pagerank.py`.

O PageRank ponderado identifica os usuários mais relevantes da rede,
considerando a direção e os pesos das arestas, além da importância dos
usuários que interagem com eles.

Inicialmente, todos os vértices recebem a mesma pontuação. A importância
é distribuída proporcionalmente aos pesos das arestas de saída, repetindo
o processo até que as pontuações atinjam a convergência.

Vértices sem arestas de saída com peso positivo têm sua importância
redistribuída igualmente entre os demais vértices da rede, incluindo
eles próprios.

**Parâmetros:**

- Fator de amortecimento: 0.85.
- Tolerância de convergência: 1e-10.
- Limite de iterações: 1000.

O resultado representa a importância estrutural dos usuários dentro da
rede, não necessariamente a quantidade de código produzido ou de
contribuições realizadas.

### Label Propagation

Arquivo: `analise/label_propagation.py`.

O algoritmo de propagação de rótulos ponderado identifica comunidades
de usuários com base nas suas interações.

Inicialmente, cada vértice recebe um rótulo próprio. Durante as iterações,
os vértices passam a adotar os rótulos predominantes entre seus vizinhos,
considerando os pesos das interações.

Para a identificação das comunidades, é utilizada uma projeção não
direcionada ponderada dos grafos.

A implementação utiliza semente aleatória 42 para favorecer a
reprodutibilidade dos resultados.

### Execução da análise

Arquivo: `executar_analise.py`.

```bash
python executar_analise.py
```

O programa carrega os dados coletados, constrói os quatro grafos e
aplica os dois algoritmos em cada um deles:

- Discussões;
- Gerenciamento de issues;
- Revisão e integração;
- Consolidado.

Para cada grafo, são apresentados:

- Quantidade de vértices e vértices ativos;
- Quantidade de arestas;
- Peso total das arestas;
- Conectividade fraca;
- Quantidade de comunidades com vértices ativos;
- Quantidade de vértices isolados;
- Os dez usuários ativos com maior PageRank;
- Comunidade de cada usuário apresentado.

Não é necessário realizar novamente a coleta nem utilizar um token do
GitHub, desde que o arquivo `dados/interacoes.json` esteja disponível.

### Exportação dos resultados

Os resultados são armazenados na pasta `dados/resultados/`:

```
dados/resultados/
  discussoes.csv
  discussoes.gexf
  issues.csv
  issues.gexf
  revisao.csv
  revisao.gexf
  consolidado.csv
  consolidado.gexf
```

Os arquivos CSV contêm os resultados dos algoritmos e os arquivos
GEXF permitem a visualização dos grafos no Gephi.

### Testes dos algoritmos

Arquivo: `tests/test_algoritmos.py`.

Foram implementados seis testes unitários para verificar:

- Distribuição de importância do PageRank em um grafo cíclico;
- Influência dos pesos das arestas no PageRank;
- Identificação de comunidades;
- Tratamento de vértices isolados;
- Tratamento de pesos negativos;
- Equivalência dos resultados entre matriz e lista de adjacência.

Para executar os testes:

```bash
python -m unittest discover -s tests -p "test_algoritmos.py" -v
```

Os seis testes foram aprovados e os dois algoritmos foram executados
com sucesso nos quatro grafos construídos com os dados do AnyPS5.

### Aplicação de demonstração

Arquivo: `menu.py`.

```bash
python menu.py
```

Menu interativo de terminal que reúne todas as etapas da análise:

| Opção | Ação |
|---|---|
| 1 | Carregar os dados coletados e construir os grafos (lista ou matriz) |
| 2 | Exibir vértices, arestas, peso total e conectividade de cada grafo |
| 3 | Executar o PageRank em um grafo escolhido |
| 4 | Executar o Label Propagation em um grafo escolhido |
| 5 | Consultar resultados (ranking e comunidades) |
| 6 | Exportar resultados e grafos para o Gephi |
| 7 | Executar a análise completa |
| 0 | Sair |

Um exemplo de execução está registrado em `saidas/resultado_menu.txt`.

### Validação dos resultados

Os resultados dos algoritmos foram avaliados com três scripts, que gravam
seus resultados em `dados/validacao/`:

- `validar_comunidades.py`: executa o Label Propagation com dez sementes
  diferentes e registra o número de comunidades e o tamanho da maior delas,
  para avaliar a estabilidade do resultado.
- `avaliar_modularidade.py`: calcula a modularidade ponderada (implementação
  própria) das comunidades encontradas em cada semente.
- `comparar_participacao.py`: calcula as correlações de Pearson e Spearman
  entre o PageRank e duas medidas de volume (número de aberturas e peso das
  interações realizadas), para distinguir volume de participação de
  importância estrutural.

`gerar_graficos.py` lê esses arquivos e gera os gráficos de
`dados/figuras/`. As saídas de terminal das execuções estão em `saidas/`.

### Resultados da execução

| Grafo | Vértices | Ativos | Arestas | Peso total | Fracamente conexo |
|---|---:|---:|---:|---:|---|
| Discussões | 1770 | 1636 | 13424 | 104826 | Não |
| Issues | 1770 | 359 | 431 | 3939 | Não |
| Revisão | 1770 | 1431 | 5151 | 167306 | Não |
| Consolidado | 1770 | 1770 | 16427 | 276071 | Sim |

O Label Propagation identificou as seguintes comunidades:

| Grafo | Comunidades ativas | Vértices isolados |
|---|---:|---:|
| Discussões | 9 | 134 |
| Issues | 3 | 1411 |
| Revisão | 2 | 339 |
| Consolidado | 3 | 0 |

No grafo consolidado, o usuário MarcZX10 apresentou a maior
pontuação de PageRank (0.02452581), seguido por JJenkx
(0.01293898) e MichonGoddijn231849 (0.01258831).

Esses resultados representam a importância estrutural dos usuários
na rede de interações durante o período analisado.
A interpretação aprofundada dos resultados e a avaliação das
comunidades fazem parte da análise do relatório final.

## Visualizações

As visualizações das redes foram feitas no Gephi e estão
armazenadas em `visualizacaoGephi/`, juntamente com os
projetos do Gephi.

Procedimento:

1. Importação dos grafos direcionados em formato GEXF.
2. Importação dos resultados dos algoritmos em CSV pelo
   Laboratório de dados.
3. Tamanho dos vértices definido pelo PageRank.
4. Cores dos vértices definidas pelas comunidades
   identificadas pelo Label Propagation.
5. Organização dos vértices utilizando o ForceAtlas 2,
   com parâmetros ajustados conforme cada rede.
6. Ajuste da aparência das arestas para melhorar a
   legibilidade das imagens.
7. Filtragem dos vértices isolados em visualizações
   específicas, sem modificar os dados originais.

O Gephi foi utilizado exclusivamente para visualização.
Os resultados do PageRank e do Label Propagation foram
obtidos pelas implementações do grupo.
