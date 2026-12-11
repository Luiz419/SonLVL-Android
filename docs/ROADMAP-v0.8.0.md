# SonLVL Android — preparação da v0.8.0

Esta branch prepara a próxima etapa sem alterar a branch main nem remover os patches já existentes.

## Regras de preservação
- Manter os patches ApplySonic2Regions.py, ApplyPerformance.py e ApplyEditorLayout.py.
- Manter ChunkBitmapCache.cs, ChunkBlockWriter.cs, EditorWorkspace.Editing.cs, MainPage.Editing.cs, ObjectPanels.cs e LevelSceneComposerFast.cs.
- Não substituir nem apagar arquivos do projeto-base sem necessidade comprovada.
- Não alterar a lógica de seleção automática do ZIP mais recente no workflow.
- Preservar o ícone fornecido para o aplicativo.
- Não declarar compatibilidade com Sonic CD até implementar e validar seu formato.

## Prioridade 1 — editor de layout
- Botões dedicados de zoom + e zoom −.
- Ações 100% e Ajustar à tela.
- Pan e zoom sem recompor a fase inteira a cada gesto.
- Seleção visual de células/chunks e indicação clara da seleção.
- Inserção, substituição e remoção de chunks com confirmação quando houver perda de dados.
- Desfazer/refazer para operações destrutivas.

## Prioridade 2 — edição de chunks e blocos
- Navegador de chunks e blocos.
- Seleção de bloco e edição de tiles.
- Atualização incremental da região afetada.
- Manter cache de bitmap e invalidação seletiva.

## Prioridade 3 — objetos
- Selecionar, mover, adicionar e remover objetos.
- Painel de propriedades contextual.
- Preservar coordenadas, tipo e parâmetros originais ao salvar.

## Prioridade 4 — importação e salvamento
- Importar imagem/textura com validação de formato e paleta.
- Pré-visualizar antes de aplicar.
- Salvar/exportar sem sobrescrever o original por padrão.

## Critérios de validação
- Compilação Debug APK.
- Testes de regressão do SonLVL.Core.
- Abrir projetos de Sonic 2 e Sonic 3 & Knuckles já suportados.
- Verificar que zoom, pan e seleção não provocam recomposição completa desnecessária.
- Medir FPS em dispositivo real; 60 FPS é meta, não garantia.
- Testar salvar, fechar e reabrir um projeto editado.

## Estado
Documento de preparação. Nenhuma funcionalidade é considerada implementada até existir código, build e teste correspondentes.


### Sprite rendering milestone — mapping decoder foundation

- Added `GenesisSpriteMappingCodec` for explicit Sonic 3K ASM mapping files: frame-table indirection, piece count, signed X/Y offsets, tile dimensions, tile index, palette, flips, and priority attributes.
- Added a regression fixture based on the uploaded Sonic 3K Elephant Block mapping format.
- The Android workflow installs this decoder and adds the regression test to the extracted source before running Core tests.
- This is only the first stage: XML `ImageFromMappings` loading, per-object sprite selection/composition, and Sonic 1/2 macro-based mapping-table expansion remain pending. The decoder rejects unsupported syntax rather than silently drawing incorrect sprites.
