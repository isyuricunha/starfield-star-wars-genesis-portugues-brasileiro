# Diretrizes de Tradução · Star Wars Genesis PT-BR

> Regras linguísticas e decisões de estilo para a tradução do francês (Genesis FR 1.4.0) para português brasileiro. Complementa o glossário.

---

## 1. Princípios gerais

### 1.1 Fidelidade ao sentido e à mecânica
- Traduzir a **intenção** e o **efeito de gameplay**, não apenas as palavras.
- Preservar negações, condições, durações, valores numéricos e promessas ao jogador.
- Se o original diz "reduz dano recebido em 20% por 5 segundos", a tradução deve dizer exatamente isso.

### 1.2 Naturalidade em PT-BR
- A frase deve soar como escrita originalmente em português brasileiro.
- Evitar calques do francês (ex: "actuellement" → "na verdade", não "atualmente"; "éventuellement" → "por fim", não "eventualmente").
- Regência verbal idiomática: "aumenta **a** chance **de** bloquear", não "para bloquear".
- Contrações naturais: "do", "da", "no", "na", "num", "numa", "pro", "pra" (em falas informais).

### 1.3 Coerência terminológica
- O **glossário é lei**. Termo definido no glossário não muda sem registro de exceção.
- Mesmo conceito = mesma tradução, exceto quando o contexto exige forma diferente (ex: "Back" no menu = "Voltar", no combate = "Recuar").
- Verificar o glossário **antes** de traduzir cada lote.

### 1.4 Integridade técnica
- **Nunca** traduzir: IDs, chaves, comandos, placeholders (`{0}`, `%s`, `<Alias=Player>`), tags, códigos de cor, caminhos, nomes de arquivo.
- Preservar **exatamente**: sequências de escape (`\n`, `\t`), aliases, variáveis, formatação, URLs.
- O validador (`validate_text`) rejeita alterações em sintaxe protegida.

---

## 2. Decisões por tipo de texto

### 2.1 Interface (UI, menus, botões, HUD)
- **Padrão**: sentence case — "Salvar jogo", "Carregar partida", "Opções de vídeo".
- Botões curtos: verbo infinitivo ou imperativo curto ("Aplicar", "Voltar", "Confirmar", "Cancelar").
- Rótulos nominais permitidos onde o original usa ("Inventário", "Mapa", "Missões").
- Verificar largura visual: abreviar só se necessário e se legível ("Config." → "Configurações").

### 2.2 Diálogos e falas (INFO, MESG, QUST)
- **Identificar**: quem fala, com quem fala, de quem fala.
- Registrar evidência: `Speaker_*`, IDs de missão, pronomes, falas adjacentes.
- Gênero do falante ≠ gênero do referente. Ex: mulher falando de homem → "ele está exausto", não "exausta".
- Jogador: usar construções neutras quando gênero variável ("Já posso ir", "Está pronto").

### 2.3 Nomes de itens, armas, armaduras (ARMO, WEAP, AMMO, etc.)
- **Materiais**: "Espada de Ferro", "Armadura de Aço" (sem artigo definido no material).
- **Entidades nomeadas**: "Espada do Rei", "Armadura da Aliança Rebelde" (com artigo se título canônico).
- Verificar `engine-shapes.json` para saber quais subcampo são FULL/DESC.
- `EDID` é identificador interno — **não traduzir**, só usar como pista de contexto.

### 2.4 Descrições de habilidades, perks, efeitos (MGEF, PERK, MISC)
- Precisão mecânica: "Causa dano ao longo do tempo" (não "Lide dano sobre tempo").
- "Aumenta a chance de bloquear" (regência correta).
- "Reduz em 20% o dano recebido por 5 segundos" (preservar todos os parâmetros).

### 2.5 Lore, livros, terminais, diários (BOOK, NOTE, QUST/CNAM/QMDT)
- Tom literário onde o original é literário.
- Não resumir, não omitir lore.
- Nomes próprios de lugares/personagens/facções: manter canônico (glossário).

### 2.6 Legendas de som e fala ambiente
- Indicações de som: `*rugido*`, `*cof cof*`, `*passos*` — manter entre asteriscos.
- Colchetes podem conter linguagem visível: preservar.

### 2.7 Scripts Papyrus (PEX)
- Apenas índices listados em `engine-shapes.json` são traduzíveis.
- Nomes internos de variáveis, funções, propriedades: **não traduzir**.
- Mensagens de log/debug/console visíveis ao jogador: traduzir.

---

## 3. Gramática e sintaxe PT-BR

### 3.1 Artigos e contrações
| Contexto | Regra |
|---|---|
| Nomes próprios de lugares (Tatooine, Dantooine) | Sem artigo: "Vou a Tatooine" |
| Títulos compostos canônicos | Conforme glossário: "A Aliança Rebelde", "O Império" |
| Nomes de itens genéricos | "Uma espada de ferro", "A armadura imperial" |
| UI/rótulos | Sem artigo: "Inventário", "Mapa", "Missões" |

### 3.2 Pronomes de tratamento
- **Padrão**: "você" (neutro, contemporâneo).
- **"Tu"**: apenas se o original usa "tu" E a cena indica intimidade/igualdade/hierarquia inferior.
- **"O senhor / A senhora"**: apenas se o original usa "vous" em contexto formal/militar/hierárquico superior.
- **Nunca** usar "vós" ou "vossa mercê".

### 3.3 Gênero e número com variáveis
- Placeholder `<Alias=Player>` → gênero desconhecido.
- **Estratégias** (ordem de preferência):
  1. Construção sem gênero: "Está pronto", "Pode ir", "Conseguiu".
  2. Reescrita nominal: "Jogador pronto", "Missão concluída".
  3. Duas versões (se motor suporta ramos): masculino / feminino.
  4. Se forçado a escolher: registrar dúvida no glossário como **provisório**.

### 3.4 Concordância com placeholders
- `{0} encontrou {1} moeda(s)` → motor deve prover ramos.
- Se **um ramo só**: "Moedas encontradas por {0}: {1}." (invariável).
- **Nunca** inventar ramos que o motor não tem.

### 3.5 Números, unidades, símbolos
- Preservar: `%d`, `%s`, `{0}`, `{1}`, `<Alias=...>`, `<Global=...>`.
- Unidades: "5 segundos", "20%", "10 metros" — espaço entre número e unidade.
- Porcentagem: "20%" (sem espaço antes de %).

---

## 4. Star Wars — Convenções canônicas PT-BR

| Conceito | Forma PT-BR | Notas |
|---|---|---|
| The Force | A Força | Capitalizado, artigo definido |
| Dark side / Light side | Lado sombrio / Lado luminoso | Minúsculo exceto início de frase |
| Jedi / Sith | Jedi / Sith | Invariáveis no plural |
| Lightsaber | Sabre de luz | Minúsculo |
| Blaster | Blaster | Invariável, termo canônico |
| Droid | Droide | Termo oficial |
| Hutt | Hutt | Espécie/família, invariável |
| Mandalorian | Mandaloriano | Povo/cultura |
| Stormtrooper | Stormtrooper | Manter original (termo icônico) |
| Clone trooper | Clone trooper | Manter original |
| Starfighter | Caça estelar | Tradução descritiva canônica |
| Capital ship | Nave capital | Tradução descritiva |
| Hyperdrive | Hiperpropulsor | Termo técnico canônico |
| Lightspeed | Velocidade da luz | Ou "hiperespaço" conforme contexto |
| The Empire | O Império | Artigo definido |
| The Rebellion / Rebel Alliance | A Rebelião / A Aliança Rebelde | Artigo definido |
| Bounty hunter | Caçador de recompensas | Profissão, feminino "caçadora" |
| Smuggler | Contrabandista | Profissão |
| Cantina | Cantina | Estabelecimento |
| Holocron | Holocron | Artefato, manter original |
| Kyber crystal | Cristal kyber | Componente do sabre |

---

## 5. Fluxo de trabalho por lote

### 5.1 Preparação
1. `python3 -B translation-work/toolkit.py resume` → ver `next_batch`.
2. Abrir `translation-work/translations/batch-XXXX.jsonl`.
3. Ler **todas** as 500 entradas: `FR`, `key`, `context`, `source_file`, `table`.
4. Consultar `context.py` para IDs ambíguos: `python3 -B translation-work/context.py 'ID#KEY'`.
5. Atualizar glossário com termos novos antes de traduzir.

### 5.2 Tradução
1. Traduzir entrada por entrada, preenchendo `PTBR`.
2. Manter `id`, `source_fingerprint`, `FR`, `key`, `row`, `table`, `source_file`, `context` **intactos**.
3. `PTBR` vazio = pendente (não traduzido).
4. **Manter o original exige exceção revisada.** Desde a correção de 2027-01-01, a toolkit rejeita PTBR idêntico ao FR (inclusive com espaços/NBSP/normalização diferentes) sem exceção registrada em `translation-work/exceptions.json` (por ID + fingerprint da fonte + justificativa). Nomes próprios e termos canônicos que devem permanecer idênticos: **deixe `PTBR` vazio e reporte o ID** para que a responsável registre a exceção; não copie o FR por conta própria.
5. Marcar dúvidas fora da string: `[REVISAR: motivo]` em nota separada.

### 5.3 Validação e aplicação
1. Gerar `entrega.json` com:
   ```json
   {
     "generation": "<do manifest.json>",
     "expected_count": N,
     "updates": [
       {"id": "...", "source_fingerprint": "...", "PTBR": "..."},
       ...
     ]
   }
   ```
2. `python3 -B translation-work/toolkit.py apply --payload entrega.json`
3. Se erros: corrigir só os rejeitados, reenviar com `--partial` se necessário.
4. `python3 -B translation-work/toolkit.py check && python3 -B translation-work/toolkit.py resume`

### 5.4 Checkpoint
- Após cada lote aplicado: `git diff translation-work/translations/batch-XXXX.jsonl`
- Commit com mensagem descritiva (ella-git-writing).
- Atualizar glossário e diretrizes se houver decisões novas.

---

## 6. Build final e verificação

### 6.1 Quando tudo traduzido
- `python3 -B translation-work/toolkit.py check` — integridade completa.
- `python3 -B translation-work/toolkit.py build` — reconstrói árvore `PTBR/`.
- `python3 -B translation-work/toolkit.py verify-output` — confere hashes.
- `python3 -B translation-work/toolkit.py package` — gera `PTBR.zip` validado.

### 6.2 Versionamento
- Commitar `PTBR/`, `translation-work/build-manifest.json`, glossário e diretrizes atualizados.
- Tag de versão seguindo semver (v1.0.0, v1.0.1, etc.).
- CI publica automaticamente em Releases (`.github/workflows/release.yml`).

---

## 7. Referências externas autorizadas

- **Microsoft Localization Style Guide (Portuguese Brazil)** — convenções de UI, capitalização, terminologia técnica.
- **Unicode CLDR** — regras de pluralização, formatos de data/número.
- **Star Wars Wiki (pt-br / en)** — nomes canônicos, apenas para confirmar glossário.
- **Genesis Modlist site / notas de versão** — mecânicas, mudanças 8.8.5, contexto de missões.
- **Aviso do pacote francês (Genesis-FR.txt)** — licença MIT, escopo do texto fonte.

---

## 8. Registro de decisões excepcionais

| Data | Termo | Decisão | Motivo | Registrado por |
|---|---|---|---|---|
| 2026-12-31 | Criação inicial | Glossário base + diretrizes | Início da tradução | Ella Mizuki |

---

*Última atualização: 2026-12-31 — Ella Mizuki*