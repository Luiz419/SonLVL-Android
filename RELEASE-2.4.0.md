# SonLVL Mobile 2.4.0

## Edição de Blocks e Chunks

- Cada arrasto do pincel de Chunks é uma única operação no histórico Undo/Redo.
- Duplicação de Blocks e Chunks com cópia de todos os dados.
- Remoção de Blocks com remapeamento das referências nas células dos Chunks.
- Remoção de Chunks com atualização da seleção.
- Confirmação antes de remover e proteção para manter pelo menos um Block e um Chunk.
- Todas as operações integram o histórico de até 100 estados.
- Android versionCode: 71.
