# Operação da tradução · Genesis 8.8.5

Este repositório atende uma distribuição de Mod Organizer 2. A fonte escolhida é **Genesis FR 1.4.0**, Nexus 17913. `EN/` é o nome convencional da árvore de entrada. Os textos vêm do pacote francês e ficam em `FR`. O sufixo `_en` seleciona o canal carregado com Starfield em inglês. A procedência está em [Genesis-FR.txt](docs/Genesis-FR.txt). A instalação original inglesa e o pacote oficial brasileiro de Starfield não foram fornecidos.

## Primeiro acesso

No Ubuntu Server 24.04 LTS ARM64, depois de clonar ou atualizar o repositório, execute na raiz:

```sh
python3 -B translation-work/toolkit.py doctor
```

Use Python 3.10 ou superior com biblioteca padrão, incluindo zlib. O teste lê os recibos e o catálogo e ensaia a reconstrução de uma tabela sintética em memória. Em caso de erro, interrompa a tradução e encaminhe a mensagem exata para manutenção. `UNSUPPORTED_ARCHITECTURE` indica sistema ou CPU incompatível, `MISSING_RUNTIME` indica versão, `MISSING_DEPENDENCY` indica arquivo ausente, `CHECKSUM_MISMATCH` indica divergência e `MALFORMED_TEST_DATA` indica falha da amostra. Se o próprio Python estiver ausente, encaminhe o erro do shell.

Após o sucesso, leia o [briefing](docs/briefing-do-jogo.md) e o [fluxo de trabalho](docs/fluxo-de-traducao.md), mantenha as diretrizes e o glossário e consulte `resume`. Os arquivos linguísticos pertencem à pessoa responsável pela tradução.

**Windows AMD64** — extração, leitura, reconstrução, testes de transação e publicação simulada exercitados com Python 3.14.8. Para a verificação local use `doctor --local`. **Ubuntu ARM64** — implementação portátil em Python, execução pendente do primeiro preflight. Sem DLLs, Mono, código nativo externo ou conexão obrigatória para o trabalho local. Testes no jogo e no serviço de publicação permanecem pendentes.

## Catálogo e comandos

Prefixe os comandos com `python3 -B translation-work/toolkit.py` ou `python -B translation-work/toolkit.py` no Windows. É possível usar o caminho absoluto do script fora da raiz. Caminhos externos relativos partem do diretório de execução. A saída é JSON, com `--json` para relatório detalhado.

| Comando | Finalidade |
| --- | --- |
| `status`, `resume` | Geração, contagem, próximo lote e ID, estado de saída e armazenamento |
| `check` | Reexaminar nativos, campos imutáveis, integridade e estrutura de traduções parciais |
| `extract --game-root "pasta extraída"` | Primeira importação em projeto vazio, com `--batch-size` de 1 a 500, padrão 500 |
| `update-sources --dry-run` | Localizar e conferir a fonte, exibindo a proposta sem gravar |
| `update-sources --game-root "pasta extraída"` | Importar e sincronizar numa operação |
| `sync` | Comparar `EN/` com a geração aceita, inclusive após troca manual dos arquivos |
| `sync --source-root "pasta"` | Sincronizar árvore completa com layout de mod |
| `sync --source-file "arquivo"` | Atualizar um arquivo com nome único no inventário |
| `diff` | Último relatório aceito e sua validade atual. Use `diff --source-root "pasta" --json` para simular outra árvore |
| `apply --payload "entrega.json"` | Aplicar somente texto aprovado por ID e impressão digital |
| `build` | Reconstruir e promover a árvore inteira apenas com cobertura integral |
| `verify-output` | Conferir hashes, geração, inventário e conclusão, sem reconstrução |
| `package` | Validar e ensaiar localmente a criação de `PTBR.zip` |
| `gc --dry-run`, `gc` | Consultar e remover apenas transações concluídas excedentes |
| `recover`, `rollback` | Recuperar uma operação interrompida ou reverter a última alteração compatível |
| `docs-status` | Consulta opcional à API do GitHub para avisos de documentação legada |

## Atualizações e procedência

A fonte do mod é a pasta extraída do Genesis FR, com `meta.ini` ao lado dos plugins. A autodetecção consulta o último caminho validado localmente, `GENESIS_FR_ROOT` e pastas Genesis FR em Downloads. Na ausência de uma única opção válida use `--game-root`. Em um servidor com o catálogo clonado, `check` e `sync` usam os arquivos versionados. O diretório bruto de instalação de Starfield tem outro conteúdo.

O arquivo [source-lock.json](source-lock.json) identifica a versão suportada e os SHA-256 dos 204 recursos. O importador recusa origens incompletas, híbridas ou sem assinatura de conteúdo conhecida. Para aceitar **outra edição**, a manutenção precisa revisar o pacote original, confirmar versões, caminhos, formatos e slots dos scripts, atualizar o inventário de confiança e os recibos dependentes e testar a nova edição. Uma mudança de posição de mensagens repetidas ou de índice PEX exige revisar a identidade. Não recalcule hashes para contornar uma falha. Após essa revisão, `update-sources` faz a importação e a sincronização incremental. Use `--dry-run` antes de aceitar uma mudança grande.

O manifesto e os campos imutáveis dos lotes são o catálogo persistente. Um arquivo que muda não invalida automaticamente todos os textos. Mudanças no texto ou contexto reiniciam apenas o registro afetado. Registros movidos mantêm o lote. Renomeações entram como remoção e inclusão. Consulte [resumo](reports/sync-latest.md), [relatório](reports/sync-latest.json) e `history/` para localizar registros anteriores, inclusive PT-BR. Na primeira importação o catálogo inteiro representa as inclusões. A última sincronização bem-sucedida continua registrada após erro. Confira a geração e `report_matches_current_source`.

## Recuperação e espaço

Apenas um escritor por vez. `translation-work/.state/` é local. O diário guarda recibo, cópias anteriores, estágio e marcadores de prontidão e conclusão. Cada aplicação grava apenas os lotes alterados. O build valida a árvore em estágio e troca diretórios no mesmo volume. Há um breve intervalo entre renomeações. Após queda, não utilize os arquivos até concluir `recover`. Se restar um lock, confira o processo e use `recover --break-lock` somente após seu encerramento. Conflitos externos e recibos corrompidos exigem preservar a pasta e investigar a divergência. Para restaurar um build anterior, restaure a revisão correspondente de textos e fontes e execute o build completo.

A retenção padrão é de 10 operações e 2 GiB, com 64 MiB de reserva livre. Uma troca completa pode necessitar simultaneamente das fontes, dos originais anteriores e do novo estágio. Para ajustar localmente use `translation-work/config.json` com `{"retention":{"count":10,"budget":2147483648,"headroom":67108864}}`. `status` mostra bytes e proteção. `gc --dry-run` lista o que pode sair, `gc` mantém o último ponto recuperável. O diário é limitado. Versione o trabalho revisado para manter histórico durável. O ZIP e o estado de máquina ficam fora do Git.

## Publicação e direitos

Antes de disponibilizar este repositório ou distribuir recursos, confirme as permissões do conteúdo de terceiros, inclusive fontes em `EN/`. O [aviso do autor](docs/Genesis-FR.txt) limita a licença MIT ao texto francês. A publicação de plugins e scripts exige registro real em `translation-work/redistribution.json` com `generation` igual à geração do manifesto, `approved` verdadeiro e `evidence` com referências às permissões aplicáveis. A ausência desse registro bloqueia a publicação. Atualize a evidência quando mudar a fonte. O aviso MIT acompanha as notas da versão.

O conteúdo original licenciado segue a [CC BY-NC-SA 4.0](../LICENSE). A [permissão adicional](../GAME-DEVELOPER-PERMISSION.md) permite integração oficial gratuita, inclusive comercial, com atribuição e apenas para direitos liberados. Siga [CONTRIBUTING.md](../CONTRIBUTING.md) antes de incorporar textos de terceiros. O pacote anterior em PT-BR precisa de revisão e autorização próprias.

Concluída a tradução, rode `check`, `build` e `verify-output`. Revise e versione juntos `PTBR/`, `translation-work/build-manifest.json` e os textos correspondentes. A [automação](../.github/workflows/release.yml) responde a alterações de `PTBR/**` na main do repositório canônico `isyuricunha/starfield-star-wars-genesis-portugues-brasileiro`. Confirme o endereço quando criar o remoto. O fluxo confere o SHA, gera o ZIP com a raiz do mod, compara a última versão estável, agrupa mudanças reais, publica v1.0.0 e incrementa o patch somente com saída diferente. O único anexo é PTBR.zip em Releases. Reexecuções retomam rascunhos compatíveis. Para um ensaio autorizado no GitHub, selecione o fluxo na main e use Run workflow com um build válido. Essa ação publica de verdade. Confira tag, anexo, digest e repetição sem incremento.

## Manutenção

```sh
python -B -m unittest discover -s translation-work/tests -v
python -B translation-work/toolkit.py doctor --local
python -B translation-work/toolkit.py check
```

[Formato e limites](docs/formato-localizacao.md). Atributos Git fixam LF nos arquivos de trabalho. Fontes e saídas são binárias para o Git. Os hashes dos arquivos revisados alimentam `toolchain.json`, cujo SHA-256 canônico vai em `runtime-support.json`. Em manutenção, confira os diffs, calcule apenas os digests alterados com a regra registrada (git-lf normaliza CRLF para LF, binary usa bytes exatos), então atualize o hash do manifesto de ferramentas e repita os testes. Esses recibos detectam divergência de bytes. A confiança no código vem da revisão do repositório.
