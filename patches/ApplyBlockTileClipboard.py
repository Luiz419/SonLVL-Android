from pathlib import Path

root = Path("source")

def one(pattern, label):
    found = list(root.rglob(pattern))
    if len(found) != 1:
        raise SystemExit(f"{label}: esperado 1 arquivo, encontrado {len(found)}")
    return found[0]

# Workspace: clipboard de TilePattern completo e seleção múltipla de Blocks.
wp = one("EditorWorkspace.cs", "EditorWorkspace.cs")
w = wp.read_text(encoding="utf-8")
if "BlockTileClipboard" not in w:
    anchor = "    public int SelectedBlockTileIndex { get; private set; } = -1;\n"
    add = anchor + """    private TilePattern? _blockTileClipboard;
    private readonly HashSet<int> _multiSelectedBlocks = new();
    public IReadOnlyCollection<int> MultiSelectedBlocks => _multiSelectedBlocks;
    public bool HasBlockTileClipboard => _blockTileClipboard.HasValue;

    public void ToggleMultiSelectedBlock(int index)
    {
        if ((uint)index >= (uint)_blocks.Count) return;
        if (!_multiSelectedBlocks.Add(index)) _multiSelectedBlocks.Remove(index);
    }

    public void ClearMultiSelectedBlocks() => _multiSelectedBlocks.Clear();

    public bool CopySelectedBlockTile()
    {
        int b = SelectedBlockIndex, t = SelectedBlockTileIndex;
        if ((uint)b >= (uint)_blocks.Count || (uint)t >= 4) return false;
        BlockPattern block = _blocks[b];
        _blockTileClipboard = t switch
        {
            0 => block.TopLeft,
            1 => block.TopRight,
            2 => block.BottomLeft,
            _ => block.BottomRight
        };
        return true;
    }

    public int PasteBlockTileToSelection()
    {
        if (_blockTileClipboard is not TilePattern tile) return 0;
        int[] targets = _multiSelectedBlocks.Count > 0
            ? _multiSelectedBlocks.Where(i => (uint)i < (uint)_blocks.Count).OrderBy(i => i).ToArray()
            : (uint)SelectedBlockIndex < (uint)_blocks.Count ? new[] { SelectedBlockIndex } : Array.Empty<int>();
        if (targets.Length == 0) return 0;
        BeginBlockChunkEditGroup();
        int changed = 0;
        foreach (int index in targets)
        {
            BlockPattern old = _blocks[index];
            BlockPattern updated = SelectedBlockTileIndex switch
            {
                0 => old with { TopLeft = tile },
                1 => old with { TopRight = tile },
                2 => old with { BottomLeft = tile },
                3 => old with { BottomRight = tile },
                _ => old
            };
            if (old != updated)
            {
                UpdateBlock(index, updated);
                changed++;
            }
        }
        EndBlockChunkEditGroup();
        return changed;
    }
"""
    if w.count(anchor) != 1: raise SystemExit("Campo SelectedBlockTileIndex não encontrado")
    w = w.replace(anchor, add, 1)
    wp.write_text(w, encoding="utf-8")

mp = one("MainPage.cs", "MainPage.cs")
m = mp.read_text(encoding="utf-8")
button = '        modes.Add(MakeButton("Duplicar bloco/chunk", DuplicateChunkBlock));\n'
extra = button + """        modes.Add(MakeButton("Copiar tile selecionado", CopyBlockTile));
        modes.Add(MakeButton("Marcar bloco para edição em lote", ToggleBlockMultiSelection));
        modes.Add(MakeButton("Limpar seleção múltipla", ClearBlockMultiSelection));
        modes.Add(MakeButton("Colar tile na seleção", PasteBlockTile));
"""
if 'MakeButton("Copiar tile selecionado"' not in m:
    if m.count(button) != 1: raise SystemExit("Botão de duplicação não encontrado")
    m = m.replace(button, extra, 1)

anchor = "    private async Task DuplicateChunkBlock()\n"
methods = """    private Task CopyBlockTile()
    {
        if (_workspace.Mode != EditorMode.Blocks || !_workspace.CopySelectedBlockTile())
            return DisplayAlert("Copiar tile", "Selecione um bloco e um dos quatro tiles primeiro.", "OK");
        _modeLabel.Text = "Tile copiado com flips, paleta e prioridade.";
        return Task.CompletedTask;
    }

    private Task ToggleBlockMultiSelection()
    {
        if (_workspace.Mode != EditorMode.Blocks || _workspace.SelectedBlockIndex < 0)
            return DisplayAlert("Seleção múltipla", "Selecione um bloco primeiro.", "OK");
        _workspace.ToggleMultiSelectedBlock(_workspace.SelectedBlockIndex);
        _modeLabel.Text = $"Blocos marcados para edição em lote: {_workspace.MultiSelectedBlocks.Count}";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

    private Task ClearBlockMultiSelection()
    {
        _workspace.ClearMultiSelectedBlocks();
        _modeLabel.Text = "Seleção múltipla limpa.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

    private Task PasteBlockTile()
    {
        if (_workspace.Mode != EditorMode.Blocks)
            return DisplayAlert("Colar tile", "Entre no modo Blocks.", "OK");
        int count = _workspace.PasteBlockTileToSelection();
        _modeLabel.Text = count == 0 ? "Nenhum tile alterado. Copie um tile e selecione o destino." : $"Tile aplicado a {count} bloco(s).";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

"""
if "private Task CopyBlockTile()" not in m:
    if m.count(anchor) != 1: raise SystemExit("Método DuplicateChunkBlock não encontrado")
    m = m.replace(anchor, methods + anchor, 1)
mp.write_text(m, encoding="utf-8")

# Release metadata and changelog.
project = one("SonLVL.Mobile.csproj", "SonLVL.Mobile.csproj")
cs = project.read_text(encoding="utf-8")
import re
cs, a = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.5.0</ApplicationDisplayVersion>", cs, count=1)
cs, b = re.subn(r"<ApplicationVersion>\d+</ApplicationVersion>", "<ApplicationVersion>72</ApplicationVersion>", cs, count=1)
if a != 1 or b != 1: raise SystemExit("Metadados de versão não encontrados")
project.write_text(cs, encoding="utf-8")
(root / "CHANGELOG-2.5.0.md").write_text("""# SonLVL Mobile 2.5.0

## Edição rápida de tiles dos Blocks

- Copiar e colar o TilePattern completo, incluindo índice, flips X/Y, banco de paleta e prioridade.
- Seleção múltipla de Blocks para aplicar o tile copiado em lote.
- Cada aplicação em lote é agrupada em uma única operação Undo/Redo.
- A seleção múltipla pode ser limpa sem alterar os dados.
- Nenhuma alteração é gravada quando o destino já contém o mesmo tile.
- Android versionCode 72.
""", encoding="utf-8")
status = root / "PORT_STATUS.md"
if status.exists():
    s = status.read_text(encoding="utf-8")
    s += "\n\n## v2.5.0\n\n- Cópia/colagem de TilePattern completo e seleção múltipla para aplicação em lote com Undo/Redo agrupado.\n"
    status.write_text(s, encoding="utf-8")
print("Ferramentas de cópia/colagem e seleção múltipla aplicadas; versão 2.5.0.")
