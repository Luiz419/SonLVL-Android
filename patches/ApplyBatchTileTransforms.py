from pathlib import Path
import re

root = Path("source")
def one(name):
    xs = list(root.rglob(name))
    if len(xs) != 1: raise SystemExit(f"{name}: esperado 1 arquivo, achei {len(xs)}")
    return xs[0]

wp = one("EditorWorkspace.cs")
w = wp.read_text(encoding="utf-8")
if "ApplyBatchTileTransform" not in w:
    anchor = "    public int PasteBlockTileToSelection()\n"
    method = """    public int ApplyBatchTileTransform(string operation)
    {
        int slot = SelectedBlockTileIndex;
        if ((uint)slot >= 4) return 0;
        int[] targets = _multiSelectedBlocks.Count > 0
            ? _multiSelectedBlocks.Where(i => (uint)i < (uint)_blocks.Count).OrderBy(i => i).ToArray()
            : (uint)SelectedBlockIndex < (uint)_blocks.Count ? new[] { SelectedBlockIndex } : Array.Empty<int>();
        if (targets.Length == 0) return 0;
        BeginBlockChunkEditGroup();
        int changed = 0;
        foreach (int index in targets)
        {
            BlockPattern old = _blocks[index];
            TilePattern tile = slot switch { 0 => old.TopLeft, 1 => old.TopRight, 2 => old.BottomLeft, _ => old.BottomRight };
            TilePattern updatedTile = operation switch
            {
                "flip-x" => tile with { XFlip = !tile.XFlip },
                "flip-y" => tile with { YFlip = !tile.YFlip },
                "priority" => tile with { Priority = !tile.Priority },
                "palette" => tile with { Palette = (byte)((tile.Palette + 1) & 3) },
                _ => tile
            };
            if (tile == updatedTile) continue;
            BlockPattern updated = slot switch
            {
                0 => old with { TopLeft = updatedTile },
                1 => old with { TopRight = updatedTile },
                2 => old with { BottomLeft = updatedTile },
                _ => old with { BottomRight = updatedTile }
            };
            UpdateBlock(index, updated);
            changed++;
        }
        EndBlockChunkEditGroup();
        return changed;
    }

"""
    if w.count(anchor) != 1: raise SystemExit("Ponto de inserção de edição em lote não encontrado")
    w = w.replace(anchor, method + anchor, 1)
    wp.write_text(w, encoding="utf-8")

mp = one("MainPage.cs")
m = mp.read_text(encoding="utf-8")
button = '        modes.Add(MakeButton("Colar tile na seleção", PasteBlockTile));\n'
extra = button + """        modes.Add(MakeButton("Flip X em lote", () => ApplyBatchTileTransform("flip-x")));
        modes.Add(MakeButton("Flip Y em lote", () => ApplyBatchTileTransform("flip-y")));
        modes.Add(MakeButton("Prioridade em lote", () => ApplyBatchTileTransform("priority")));
        modes.Add(MakeButton("Próxima paleta em lote", () => ApplyBatchTileTransform("palette")));
"""
if 'MakeButton("Flip X em lote"' not in m:
    if m.count(button) != 1: raise SystemExit("Botão Colar tile não encontrado")
    m = m.replace(button, extra, 1)

anchor = "    private Task CopyBlockTile()\n"
method = """    private Task ApplyBatchTileTransform(string operation)
    {
        if (_workspace.Mode != EditorMode.Blocks)
            return DisplayAlert("Edição em lote", "Entre no modo Blocks e selecione um quadrante de tile.", "OK");
        int count = _workspace.ApplyBatchTileTransform(operation);
        _modeLabel.Text = count == 0
            ? "Nenhum bloco alterado. Selecione o quadrante e marque os Blocks."
            : $"Operação aplicada a {count} bloco(s). Use Desfazer para reverter em uma única etapa.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

"""
if "private Task ApplyBatchTileTransform(string operation)" not in m:
    if m.count(anchor) != 1: raise SystemExit("Método CopyBlockTile não encontrado")
    m = m.replace(anchor, method + anchor, 1)
mp.write_text(m, encoding="utf-8")

project = one("SonLVL.Mobile.csproj")
cs = project.read_text(encoding="utf-8")
cs, a = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.6.0</ApplicationDisplayVersion>", cs, count=1)
cs, b = re.subn(r"<ApplicationVersion>\d+</ApplicationVersion>", "<ApplicationVersion>73</ApplicationVersion>", cs, count=1)
if a != 1 or b != 1: raise SystemExit("Metadados de versão não encontrados")
project.write_text(cs, encoding="utf-8")
(root / "CHANGELOG-2.6.0.md").write_text("""# SonLVL Mobile 2.6.0

## Transformações de tiles em lote

- Flip X e Flip Y em lote para o quadrante selecionado nos Blocks marcados.
- Alternância de prioridade em lote.
- Ciclagem do banco de paleta (0–3) em lote.
- Operações agrupadas em um único estado Undo/Redo.
- Preserva índice do tile e as demais propriedades que não estão sendo editadas.
- Android versionCode 73.
""", encoding="utf-8")
print("Edição em lote de flips, prioridade e paleta aplicada; versão 2.6.0.")
