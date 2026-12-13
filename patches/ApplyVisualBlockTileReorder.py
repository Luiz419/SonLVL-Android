from pathlib import Path
import re

root = Path("source")

def one(name):
    files = list(root.rglob(name))
    if len(files) != 1:
        raise SystemExit(f"{name}: esperado 1 arquivo, encontrado {len(files)}")
    return files[0]

wp = one("EditorWorkspace.cs")
w = wp.read_text(encoding="utf-8")
if "SwapSelectedBlockTile(int deltaX, int deltaY)" not in w:
    anchor = "    public int ApplyBatchTileTransform(string operation)\n"
    method = """    public bool SwapSelectedBlockTile(int deltaX, int deltaY)
    {
        int from = SelectedBlockTileIndex;
        if ((uint)from >= 4 || (uint)SelectedBlockIndex >= (uint)_blocks.Count) return false;
        int x = from % 2 + deltaX;
        int y = from / 2 + deltaY;
        if ((uint)x >= 2 || (uint)y >= 2) return false;
        int to = y * 2 + x;
        if (to == from) return false;

        BlockPattern old = _blocks[SelectedBlockIndex];
        TilePattern GetTile(BlockPattern block, int slot) => slot switch
        {
            0 => block.TopLeft, 1 => block.TopRight,
            2 => block.BottomLeft, _ => block.BottomRight
        };
        BlockPattern SetTile(BlockPattern block, int slot, TilePattern tile) => slot switch
        {
            0 => block with { TopLeft = tile },
            1 => block with { TopRight = tile },
            2 => block with { BottomLeft = tile },
            _ => block with { BottomRight = tile }
        };

        TilePattern first = GetTile(old, from);
        TilePattern second = GetTile(old, to);
        BlockPattern updated = SetTile(SetTile(old, from, second), to, first);
        UpdateBlock(SelectedBlockIndex, updated);
        SelectedBlockTileIndex = to;
        return true;
    }

"""
    if w.count(anchor) != 1:
        raise SystemExit("Ponto de inserção no EditorWorkspace não encontrado")
    w = w.replace(anchor, method + anchor, 1)
    wp.write_text(w, encoding="utf-8")

mp = one("MainPage.cs")
m = mp.read_text(encoding="utf-8")
anchor_button = '        modes.Add(MakeButton("Próxima paleta em lote", () => ApplyBatchTileTransform("palette")));\n'
buttons = anchor_button + """        modes.Add(MakeButton("Mover tile ←", () => SwapSelectedBlockTile(-1, 0)));
        modes.Add(MakeButton("Mover tile →", () => SwapSelectedBlockTile(1, 0)));
        modes.Add(MakeButton("Mover tile ↑", () => SwapSelectedBlockTile(0, -1)));
        modes.Add(MakeButton("Mover tile ↓", () => SwapSelectedBlockTile(0, 1)));
"""
if 'MakeButton("Mover tile ←"' not in m:
    if m.count(anchor_button) != 1:
        raise SystemExit("Botão da paleta em lote não encontrado")
    m = m.replace(anchor_button, buttons, 1)

anchor_method = "    private Task ApplyBatchTileTransform(string operation)\n"
method = """    private Task SwapSelectedBlockTile(int deltaX, int deltaY)
    {
        if (_workspace.Mode != EditorMode.Blocks)
            return DisplayAlert("Editor de Blocks", "Entre no modo Blocks e selecione um tile.", "OK");
        if (!_workspace.SwapSelectedBlockTile(deltaX, deltaY))
        {
            _modeLabel.Text = "Movimento fora do Block ou tile não selecionado.";
            return Task.CompletedTask;
        }
        _modeLabel.Text = $"Tile movido para a posição {_workspace.SelectedBlockTileIndex + 1}. Use Desfazer para reverter.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

"""
if "private Task SwapSelectedBlockTile(int deltaX, int deltaY)" not in m:
    if m.count(anchor_method) != 1:
        raise SystemExit("Método de transformações em lote não encontrado")
    m = m.replace(anchor_method, method + anchor_method, 1)
mp.write_text(m, encoding="utf-8")

project = one("SonLVL.Mobile.csproj")
cs = project.read_text(encoding="utf-8")
cs, a = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.7.0</ApplicationDisplayVersion>", cs, count=1)
cs, b = re.subn(r"<ApplicationVersion>\\d+</ApplicationVersion>", "<ApplicationVersion>74</ApplicationVersion>", cs, count=1)
if a != 1 or b != 1:
    raise SystemExit("Metadados de versão não encontrados")
project.write_text(cs, encoding="utf-8")

(root / "CHANGELOG-2.7.0.md").write_text("""# SonLVL Mobile 2.7.0

## Organização visual dos tiles de Blocks

- Move o tile selecionado entre os quatro quadrantes do Block usando os comandos direcionais.
- A operação troca os dois TilePatterns completos, preservando tile ID, flips, paleta e prioridade.
- A seleção acompanha o tile para sua nova posição.
- Cada troca é registrada como uma única operação no histórico Undo/Redo.
- Movimentos para fora dos limites do Block são bloqueados.
- Android versionCode 74.
""", encoding="utf-8")
print("Editor de movimentação visual dos tiles aplicado; versão 2.7.0.")
