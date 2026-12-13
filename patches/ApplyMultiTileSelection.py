from pathlib import Path
import re

root = Path("source")

def one(name):
    xs = list(root.rglob(name))
    if len(xs) != 1:
        raise SystemExit(f"{name}: esperado 1 arquivo, encontrado {len(xs)}")
    return xs[0]

def ensure_using(text, directive):
    if directive in text:
        return text
    i = text.find("namespace ")
    if i < 0:
        raise SystemExit("Namespace não encontrado para inserir using")
    return text[:i] + directive + "\n" + text[i:]

wp = one("EditorWorkspace.cs")
w = wp.read_text(encoding="utf-8")
w = ensure_using(w, "using System.Collections.Generic;")

if "ToggleArtTileMultiSelect" not in w:
    anchor = "    private byte[,]? _artTileClipboard;\n"
    code = """    private readonly List<int> _selectedArtTiles = new();
    public IReadOnlyList<int> SelectedArtTileIndices => _selectedArtTiles;
    public bool ArtTileMultiSelectEnabled { get; private set; }

    public void ToggleArtTileMultiSelect()
    {
        ArtTileMultiSelectEnabled = !ArtTileMultiSelectEnabled;
        if (!ArtTileMultiSelectEnabled)
        {
            _selectedArtTiles.Clear();
            if (SelectedArtTileIndex >= 0) _selectedArtTiles.Add(SelectedArtTileIndex);
        }
    }

    public void SelectOrToggleArtTile(int index)
    {
        int count = ArtTileColumns * ArtTileRows;
        if (index < 0 || index >= count) return;
        SelectedArtTileIndex = index;
        if (!ArtTileMultiSelectEnabled)
        {
            _selectedArtTiles.Clear();
            _selectedArtTiles.Add(index);
            return;
        }
        if (_selectedArtTiles.Contains(index)) _selectedArtTiles.Remove(index);
        else _selectedArtTiles.Add(index);
        if (_selectedArtTiles.Count == 0) SelectedArtTileIndex = -1;
    }

    public void SelectAllArtTiles()
    {
        _selectedArtTiles.Clear();
        int count = ArtTileColumns * ArtTileRows;
        for (int i = 0; i < count; i++) _selectedArtTiles.Add(i);
        SelectedArtTileIndex = count > 0 ? count - 1 : -1;
    }

    public void ClearArtTileSelection()
    {
        _selectedArtTiles.Clear();
        SelectedArtTileIndex = -1;
    }

    // operation: 0 = flip X, 1 = flip Y, 2 = rotate clockwise.
    public bool TransformSelectedArtTiles(int operation)
    {
        if (ArtPixels is not { } art || _selectedArtTiles.Count == 0 ||
            operation < 0 || operation > 2) return false;
        int columns = ArtTileColumns;
        var valid = _selectedArtTiles
            .Where(i => i >= 0 && i < columns * ArtTileRows)
            .Where(i => (i % columns) * 8 + 8 <= art.GetLength(0) &&
                        (i / columns) * 8 + 8 <= art.GetLength(1))
            .ToArray();
        if (valid.Length == 0) return false;

        BeginArtTileStroke();
        foreach (int index in valid)
        {
            int ox = (index % columns) * 8;
            int oy = (index / columns) * 8;
            var source = new byte[8, 8];
            for (int y = 0; y < 8; y++)
                for (int x = 0; x < 8; x++)
                    source[x, y] = art[ox + x, oy + y];

            for (int y = 0; y < 8; y++)
                for (int x = 0; x < 8; x++)
                {
                    int dx = operation == 0 ? 7 - x : operation == 2 ? 7 - y : x;
                    int dy = operation == 1 ? 7 - y : operation == 2 ? x : y;
                    art[ox + dx, oy + dy] = source[x, y];
                }
        }
        EndArtTileStroke();
        return true;
    }

"""
    if w.count(anchor) != 1:
        raise SystemExit("Âncora da área de transferência de Tiles não encontrada")
    w = w.replace(anchor, code + anchor, 1)
    wp.write_text(w, encoding="utf-8")

mp = one("MainPage.cs")
m = mp.read_text(encoding="utf-8")
button_anchor = '        modes.Add(MakeButton("Girar Tile 90°", RotateSelectedArtTile));\n'
buttons = button_anchor + """        modes.Add(MakeButton("Seleção múltipla de Tiles", ToggleArtTileMultiSelect));
        modes.Add(MakeButton("Selecionar todos os Tiles", SelectAllArtTiles));
        modes.Add(MakeButton("Limpar seleção de Tiles", ClearArtTileSelection));
        modes.Add(MakeButton("Espelhar seleção X", () => TransformSelectedArtTiles(0)));
        modes.Add(MakeButton("Espelhar seleção Y", () => TransformSelectedArtTiles(1)));
        modes.Add(MakeButton("Girar seleção 90°", () => TransformSelectedArtTiles(2)));
"""
if 'MakeButton("Seleção múltipla de Tiles"' not in m:
    if m.count(button_anchor) != 1:
        raise SystemExit("Âncora dos botões avançados de Tiles não encontrada")
    m = m.replace(button_anchor, buttons, 1)

old = """        _workspace.SelectArtTile(index);\n        _modeLabel.Text = $"Tile {index:X3} • posição {(int)x % 8},{(int)y % 8} • 8×8 pixels.";\n"""
new = """        _workspace.SelectOrToggleArtTile(index);
        _modeLabel.Text = _workspace.ArtTileMultiSelectEnabled
            ? $"Seleção múltipla: {_workspace.SelectedArtTileIndices.Count} Tiles."
            : $"Tile {index:X3} • posição {(int)x % 8},{(int)y % 8} • 8×8 pixels.";
"""
if old in m:
    m = m.replace(old, new, 1)
elif "SelectOrToggleArtTile(index)" not in m:
    raise SystemExit("Chamada de seleção de Tile não encontrada")

helper_anchor = "    private Task CopySelectedArtTile()\n"
helpers = """    private Task ToggleArtTileMultiSelect()
    {
        _workspace.ToggleArtTileMultiSelect();
        _modeLabel.Text = _workspace.ArtTileMultiSelectEnabled
            ? "Seleção múltipla ativada: toque nos Tiles para adicionar ou remover."
            : "Seleção múltipla desativada.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

    private Task SelectAllArtTiles()
    {
        _workspace.SelectAllArtTiles();
        _modeLabel.Text = $"Todos os {_workspace.SelectedArtTileIndices.Count} Tiles completos selecionados.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

    private Task ClearArtTileSelection()
    {
        _workspace.ClearArtTileSelection();
        _modeLabel.Text = "Seleção de Tiles limpa.";
        _canvas.Invalidate();
        return Task.CompletedTask;
    }

    private Task TransformSelectedArtTiles(int operation)
    {
        bool ok = _workspace.TransformSelectedArtTiles(operation);
        if (ok) _canvas.Invalidate();
        else return DisplayAlert("Editor de Tiles", "Selecione pelo menos um Tile completo de 8×8.", "OK");
        _modeLabel.Text = $"Transformação aplicada a {_workspace.SelectedArtTileIndices.Count} Tiles. Use Undo para desfazer.";
        return Task.CompletedTask;
    }

"""
if "private Task ToggleArtTileMultiSelect()" not in m:
    if m.count(helper_anchor) != 1:
        raise SystemExit("Ponto de inserção dos comandos de seleção múltipla não encontrado")
    m = m.replace(helper_anchor, helpers + helper_anchor, 1)
mp.write_text(m, encoding="utf-8")

dp = one("PixelCanvasDrawable.cs")
d = dp.read_text(encoding="utf-8")
old = """        if (workspace.SelectedArtTileIndex >= 0 && workspace.ArtTileColumns > 0)
        {
            int tx = workspace.SelectedArtTileIndex % workspace.ArtTileColumns;
            int ty = workspace.SelectedArtTileIndex / workspace.ArtTileColumns;
            canvas.StrokeColor = Color.FromArgb("#FFD34E");
            canvas.StrokeSize = 2.2f;
            canvas.DrawRectangle(tx * 16f, ty * 16f, Math.Min(8, width - tx * 8) * 2f, Math.Min(8, height - ty * 8) * 2f);
        }
"""
new = """        if (workspace.ArtTileColumns > 0)
        {
            canvas.StrokeColor = Color.FromArgb("#FFD34E");
            canvas.StrokeSize = 2.2f;
            foreach (int index in workspace.SelectedArtTileIndices)
            {
                int tx = index % workspace.ArtTileColumns;
                int ty = index / workspace.ArtTileColumns;
                if (tx * 8 >= width || ty * 8 >= height) continue;
                canvas.DrawRectangle(tx * 16f, ty * 16f,
                    Math.Min(8, width - tx * 8) * 2f,
                    Math.Min(8, height - ty * 8) * 2f);
            }
        }
"""
if old in d:
    d = d.replace(old, new, 1)
elif "foreach (int index in workspace.SelectedArtTileIndices)" not in d:
    raise SystemExit("Contorno do Tile selecionado não encontrado")
dp.write_text(d, encoding="utf-8")

project = one("SonLVL.Mobile.csproj")
cs = project.read_text(encoding="utf-8")
cs, a = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>3.1.0</ApplicationDisplayVersion>", cs, count=1)
cs, b = re.subn(r"<ApplicationVersion>\d+</ApplicationVersion>", "<ApplicationVersion>78</ApplicationVersion>", cs, count=1)
if a != 1 or b != 1:
    raise SystemExit("Metadados de versão não encontrados")
project.write_text(cs, encoding="utf-8")

(root / "CHANGELOG-3.1.0.md").write_text("""# SonLVL Mobile 3.1.0

## Seleção múltipla e transformações em lote de Tiles

- Seleção individual ou múltipla de Tiles no atlas.
- Comandos para selecionar todos os Tiles ou limpar a seleção.
- Contorno visual para cada Tile selecionado.
- Espelhamento horizontal/vertical e rotação de 90° aplicados a toda a seleção.
- Cada transformação em lote gera um único estado de Undo/Redo.
- Android versionCode 78.
""", encoding="utf-8")
print("Seleção múltipla e transformações em lote de Tiles aplicadas; versão 3.1.0.")
