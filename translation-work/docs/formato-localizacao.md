# Formato e limites da edição 8.8.5

## Raiz de distribuição

O mod francês 1.4.0 substitui recursos na árvore virtual Data do MO2. `EN/<caminho>` → `PTBR/<caminho>` → `<caminho>` na raiz de PTBR.zip. A instalação mantém Starfield em inglês para reproduzir as falas. `meta.ini` e o guia do pacote identificam a origem, ficam fora da árvore nativa. A origem de confiança é [source-lock.json](../source-lock.json). O [aviso de origem](Genesis-FR.txt) contém as instruções e a licença do texto francês.

## Leitura e reescrita

| Recurso | Arquivos | Unidades | Identidade dentro do arquivo |
| --- | ---: | ---: | --- |
| Plugins ESM | 143 | 44.515 | Tipo, FormID hexadecimal, subcampo, ocorrência |
| STRINGS | 14 | 60.177 | ID inteiro da tabela |
| ILSTRINGS | 13 | 162.830 | ID inteiro da tabela |
| DLSTRINGS | 13 | 10.278 | ID inteiro da tabela |
| Papyrus PEX | 20 | 76 | Índice revisado do pool |
| Interface | 1 | 3.050 | Chave iniciada por $ |

A árvore é sensível à grafia. `id` junta caminho, # e chave. `row` indica posição lógica entre unidades editáveis no arquivo. A posição no JSONL não orienta o build. Os 562 lotes iniciais contêm 561 grupos de 500 e um de 426. Campos vazios e somente espaços permanecem nativos. Existem identificadores de aparência técnica mesmo em campos de exibição. Confira o contexto e preserve literalmente os que precisem continuar iguais.

- **ESM.** Cabeçalhos TES4 e GRUP de 24 bytes, little-endian. Recalcular tamanhos de registros e grupos ascendentes ao mudar texto. Registros com bit 0x40000 usam tamanho descomprimido e zlib. Suporte a subcampos estendidos XXXX. Preservar bytes de campos intocados, inclusive VMAD, referências, parâmetros, condições e IDs. O adaptador considera FULL, DESC, os pares de [engine-shapes.json](../engine-shapes.json), configurações GMST de texto e a ação PERK com EPFT 07. O levantamento comparou registros de plugins em dois idiomas. Plugins com flag de tabela externa exigem outro adaptador. O escopo exclui conteúdo desconhecido em estruturas opacas.
- **Dois casos legados.** Em Ascension.esm, MISC 000777FD conserva o sufixo 85 8F do campo FULL. Em StarWarsGenesisOverridePatch.esm, ALCH 0003D3A8 tem uma origem Windows-1252. A cópia sem alteração mantém esses bytes. Ao editar o segundo campo, o adaptador produz UTF-8 conforme os demais textos. A renderização precisa de conferência no jogo.
- **Tabelas.** Contagem e tamanho seguidos por pares de ID e deslocamento de 32 bits. STRINGS usa UTF-8 com NUL. DLSTRINGS e ILSTRINGS incluem o comprimento com NUL. Das 234.702 chaves, 1.417 não têm conteúdo editável. Doze arquivos vazios também integram a saída. O build reindexa offsets quando necessário.
- **Interface.** UTF-16LE com BOM, separação por tabulação, quebras e tabulação final preservadas. As três repetições idênticas de `$My Library`, `$OUTPOSTS` e `$SHOWOBJECTIVES` compartilham tradução. `$SaveGameContentIsMissing` permanece vazio. Repetições divergentes bloqueiam a leitura.
- **PEX.** Cabeçalho DE C0 57 FA 03 0C 04 00, pool com comprimentos de 16 bits. Os 76 índices estão restritos à versão conferida, por comparação das mensagens dos 20 scripts com o pacote anterior. Nomes internos e corpo de instruções ficam intactos. A lista de índices precisa de nova inspeção após recompilação.

Os campos de contexto registram EDID, indicadores de diálogo e condições disponíveis. Nos scripts a identidade da classe serve de pista. A chave `INFO` não garante o gênero do ator. Consulte `context.py` e o briefing para exemplos e limitações. IDs de registros dependem dos masters. Reordenação de masters, slots PEX ou subcampos repetidos exige verificação de identidade antes de admitir uma nova edição.

`source_fingerprint` cobre fonte, caminho, chave e contexto, excluindo posição, tradução e o próprio digest. O manifesto fixa SHA-256 da projeção imutável de cada lote. As proteções textuais exigem a sequência original de aliases, variáveis, tags, formatos, URLs e controles reconhecidos. O teto conservador é 65.534 bytes UTF-8 por valor. A reabertura dos arquivos reconstruídos compara as unidades por ID. A ferramenta não resolve a precedência entre mods em execução, nem comprova que cada registro seja alcançável ou que a localização abranja texto em imagens ou em toda a instalação.
