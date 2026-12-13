from pathlib import Path
import re

root = Path("source")

def one(name):
    files = list(root.rglob(name))
    if len(files) != 1:
        raise SystemExit(f"{name}: esperado 1 arquivo, encontrado {len(files)}")
    return files[0]

main_path = one("MainPage.cs")
main = main_path.read_text(encoding="utf-8")

anchor = '        modes.Add(MakeButton("Solidez 2", () => { CycleChunkSolidity2(); return Task.CompletedTask; }));\n'
buttons = anchor + """        modes.Add(MakeButton("Preencher Chunk com bloco", FillSelectedChunk));
        modes.Add(MakeButton("Substituir bloco no Chunk", ReplaceBlockInSelectedChunk));
"""
if 'MakeButton("Preencher Chunk com bloco"' not in main:
    if main.count(anchor) != 1:
        raise SystemExit("Atalho Solidez 2 não encontrado")
    main = main.replace(anchor, buttons, 1)

method_anchor = "    private bool TryGetSelectedChunkCell(out int chunkIndex, out int cellIndex, out ChunkBlockEntry entry)\n"
methods = """    private Task FillSelectedChunk()
    {
        if (_workspace.Mode != EditorMode.Chunks ||
            _workspace.SelectedChunkIndex < 0 || _workspace.SelectedChunkIndex >= _workspace.Chunks.Count ||
            _workspace.SelectedBlockIndex < 0 || _workspace.SelectedBlockIndex >= _workspace.Blocks.Count)
        {
            _modeLabel.Text = "Selecione um Chunk e um Block antes de preencher.";
            return Task.CompletedTask;
        }

        int chunkIndex = _workspace.SelectedChunkIndex;
        ushort blockIndex = (ushort)_workspace.SelectedBlockIndex;
        _workspace.BeginBlockChunkEditGroup();
        int changed = 0;
        for (int i = 0; i < 64; i++)
        {
            ChunkBlockEntry old = _workspace.Chunks[chunkIndex][i];
            if (old.Block == blockIndex) continue;
            _workspace.UpdateChunkCell(chunkIndex, i, old with { Block = blockIndex });
            changed++;
        }
        _workspace.EndBlockChunkEditGroup();
        _modeLabel.Text = $"Chunk {chunkIndex:X2}: {changed} células preenchidas com o bloco {blockIndex:X3}.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

    private Task ReplaceBlockInSelectedChunk()
    {
        if (_workspace.Mode != EditorMode.Chunks ||
            _workspace.SelectedChunkIndex < 0 || _workspace.SelectedChunkIndex >= _workspace.Chunks.Count ||
            _workspace.SelectedChunkCellIndex < 0 || _workspace.SelectedChunkCellIndex >= 64 ||
            _workspace.SelectedBlockIndex < 0 || _workspace.SelectedBlockIndex >= _workspace.Blocks.Count)
        {
            _modeLabel.Text = "Selecione uma célula de origem e um Block de destino.";
            return Task.CompletedTask;
        }

        int chunkIndex = _workspace.SelectedChunkIndex;
        int cellIndex = _workspace.SelectedChunkCellIndex;
        ushort sourceBlock = _workspace.Chunks[chunkIndex][cellIndex].Block;
        ushort targetBlock = (ushort)_workspace.SelectedBlockIndex;
        if (sourceBlock == targetBlock)
        {
            _modeLabel.Text = "O bloco de origem já é o bloco selecionado.";
            return Task.CompletedTask;
        }

        _workspace.BeginBlockChunkEditGroup();
        int changed = 0;
        for (int i = 0; i < 64; i++)
        {
            ChunkBlockEntry old = _workspace.Chunks[chunkIndex][i];
            if (old.Block != sourceBlock) continue;
            _workspace.UpdateChunkCell(chunkIndex, i, old with { Block = targetBlock });
            changed++;
        }
        _workspace.EndBlockChunkEditGroup();
        _modeLabel.Text = $"Chunk {chunkIndex:X2}: {changed} ocorrências do bloco {sourceBlock:X3} substituídas por {targetBlock:X3}.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

"""
if "private Task FillSelectedChunk()" not in main:
    if main.count(method_anchor) != 1:
        raise SystemExit("Ponto de inserção dos métodos de Chunk não encontrado")
    main = main.replace(method_anchor, methods + method_anchor, 1)
main_path.write_text(main, encoding="utf-8")

project = one("SonLVL.Mobile.csproj")
cs = project.read_text(encoding="utf-8")
cs, a = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.8.0</ApplicationDisplayVersion>", cs, count=1)
cs, b = re.subn(r"<ApplicationVersion>\\d+</ApplicationVersion>", "<ApplicationVersion>75</ApplicationVersion>", cs, count=1)
if a != 1 or b != 1:
    raise SystemExit("Metadados de versão não encontrados")
project.write_text(cs, encoding="utf-8")

(root / "CHANGELOG-2.8.0.md").write_text("""# SonLVL Mobile 2.8.0

## Ferramentas de edição em lote de Chunks

- Preenche as 64 células do Chunk selecionado com o Block ativo.
- Substitui todas as ocorrências do Block indicado pela célula selecionada pelo Block ativo.
- As operações preservam flips X/Y e Solidity 1/2 de cada célula.
- Cada operação em lote é agrupada em um único estado Undo/Redo.
- Atualiza a prévia do Chunk após a operação.
- Android versionCode 75.
""", encoding="utf-8")
print("Ferramentas de preenchimento e substituição de Blocks em Chunks aplicadas; versão 2.8.0.")
