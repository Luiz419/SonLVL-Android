# Plano de patches SonLVL-Android

Esta sequência documenta e organiza as próximas alterações. O código-fonte do aplicativo está empacotado em `SonLVL-Android-Port-v2.7.0.zip`; os scripts de patch devem ser aplicados ao conteúdo extraído em `source/`.

## Sequência planejada

1. **Bounds e câmera**
   - Criar editor para limites horizontal/vertical da câmera/fase.
   - Recalcular limites a partir do tamanho real do layout e dos chunks adicionados.
   - Corrigir o caso em que a câmera fica presa no fim original do ato/placa de fim, mesmo quando o layout foi expandido.
   - Permitir ajustar e visualizar os limites sem quebrar o pan/zoom já existente.

2. **Editor de água**
   - Adicionar edição de água para layout expandido.
   - Permitir ajustar posição, extensão e limites da água, respeitando o formato do jogo selecionado.

3. **Ferramentas de limpeza/otimização de ROM**
   - Permitir selecionar recursos dispensáveis (ex.: áudio SEGA, músicas/efeitos, fases/objetos não usados) para remoção.
   - Mostrar seleção/estimativa antes de remover; não apagar arquivos fonte automaticamente.

4. **ODs e gráficos**
   - Permitir editar ODs não usados.
   - Escolher quais gráficos são carregados no projeto.

5. **Disassemblies e compilação**
   - Melhorar compatibilidade e compilação dos disassemblies de Sonic 1 e Sonic 2, incluindo protótipos conforme suporte dos projetos-base.

## Restrições
- Sonic CD permanece fora do escopo.
- Preservar patches/otimizações existentes, inclusive alterações Claude/oarch; não remover arquivos existentes.
- Aplicar patches de forma idempotente, com verificações de assinatura e falha explícita se o código-alvo não corresponder.
- Compilar/testar após cada grupo de mudanças antes de avançar.
