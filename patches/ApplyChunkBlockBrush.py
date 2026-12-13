from pathlib import Path

root = Path("source")
files = list(root.rglob("MainPage.cs"))
files = [p for p in files if p.parent.name == "SonLVL.Mobile"]
if len(files) != 1:
    raise SystemExit(f"MainPage: esperado 1 arquivo, encontrado {len(files)}")
path = files[0]
text = path.read_text(encoding="utf-8")

def replace_once(old, new, label):
    global text
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"{label}: esperado 1 ocorrência, encontrado {count}")
    text = text.replace(old, new, 1)

replace_once(
    "    private bool _paintingLayout;\n",
    "    private bool _paintingLayout;\n    private bool _paintingChunk;\n",
    "campo de pintura de chunk")

replace_once(
"""            if (_workspace.Mode == EditorMode.Chunks)
            {
                SelectChunkCellAt(touch.X, touch.Y);
                return;
            }
""",
"""            if (_workspace.Mode == EditorMode.Chunks)
            {
                _paintingChunk = _workspace.SelectedBlockIndex >= 0;
                SelectChunkCellAt(touch.X, touch.Y);
                if (_paintingChunk) PaintChunkAt(touch.X, touch.Y);
                return;
            }
""",
    "início do pincel de chunk")

replace_once(
"""            if (_rectangleSelecting)
            {
                double x = (touch.X - _workspace.PanX) / _workspace.Zoom * (128d / 24d);
""",
"""            if (_paintingChunk)
            {
                PaintChunkAt(touch.X, touch.Y);
                return;
            }
            if (_rectangleSelecting)
            {
                double x = (touch.X - _workspace.PanX) / _workspace.Zoom * (128d / 24d);
""",
    "arraste do pincel de chunk")

replace_once(
"""            bool changed = _paintingLayout;
            _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue;
""",
"""            bool changed = _paintingLayout;
            _paintingChunk = false;
            _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue;
""",
    "fim da pintura")

replace_once(
"""        _canvas.CancelInteraction += (_, _) => { _rectangleSelecting = false; _workspace.CancelRectangleSelection(); _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue; _canvas.Invalidate(); };
""",
"""        _canvas.CancelInteraction += (_, _) => { _rectangleSelecting = false; _workspace.CancelRectangleSelection(); _paintingChunk = false; _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue; _canvas.Invalidate(); };
""",
    "cancelamento da pintura")

replace_once(
"""                if (_paintingLayout || _rectangleSelecting || _workspace.Mode == EditorMode.Collision || (_workspace.Mode == EditorMode.Objects && _workspace.RectangleSelectionEnabled)) return;
""",
"""                if (_paintingLayout || _paintingChunk || _rectangleSelecting || _workspace.Mode == EditorMode.Collision || (_workspace.Mode == EditorMode.Objects && _workspace.RectangleSelectionEnabled)) return;
""",
    "bloqueio do pan durante pincel")

needle = """    private void SelectPaletteColorAt(float screenX, float screenY)
"""
method = """    private void PaintChunkAt(float screenX, float screenY)
    {
        const float cellSize = 28f;
        int blockIndex = _workspace.SelectedBlockIndex;
        int chunkIndex = _workspace.SelectedChunkIndex;
        if (blockIndex < 0 || blockIndex >= _workspace.Blocks.Count ||
            chunkIndex < 0 || chunkIndex >= _workspace.Chunks.Count) return;

        float x = (screenX - (float)_workspace.PanX) / (float)_workspace.Zoom;
        float y = (screenY - (float)_workspace.PanY) / (float)_workspace.Zoom;
        if (x < 0 || y < 0 || x >= cellSize * 8 || y >= cellSize * 8) return;
        int cellIndex = (int)(y / cellSize) * 8 + (int)(x / cellSize);
        ChunkBlockEntry old = _workspace.Chunks[chunkIndex][cellIndex];
        if (old.Block == blockIndex) return;
        _workspace.UpdateChunkCell(chunkIndex, cellIndex, old with { Block = (ushort)blockIndex });
        _modeLabel.Text = $"Pincel de bloco {blockIndex:X3} • chunk {chunkIndex:X2} • célula {cellIndex:X2}";
        _canvas.Invalidate();
    }

"""
if text.count(needle) != 1:
    raise SystemExit("Ponto de inserção PaintChunkAt não encontrado")
text = text.replace(needle, method + needle, 1)

path.write_text(text, encoding="utf-8")

project_files = list(root.rglob("SonLVL.Mobile.csproj"))
if len(project_files) != 1:
    raise SystemExit(f"csproj: esperado 1, encontrado {len(project_files)}")
project = project_files[0]
csproj = project.read_text(encoding="utf-8")
csproj = csproj.replace("<ApplicationDisplayVersion>1.9.0</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.0.0</ApplicationDisplayVersion>")
csproj = csproj.replace("<ApplicationVersion>66</ApplicationVersion>", "<ApplicationVersion>67</ApplicationVersion>")
project.write_text(csproj, encoding="utf-8")

(root / "CHANGELOG-2.0.0.md").write_text("""# SonLVL Mobile 2.0.0

## Pincel de Blocks para edição de Chunks

- Selecione um bloco no catálogo Blocks.
- Mude para o modo Chunks: o bloco selecionado passa a ser o bloco ativo do pincel.
- Toque e arraste sobre a grade 8×8 para aplicar o bloco às células.
- A edição preserva os atributos já existentes da célula: flips X/Y e solidez 1/2.
- A pintura marca os dados como alterados para exportação.
- O gesto de pintura não move o canvas; o pan volta a funcionar normalmente quando o pincel não está ativo.
- A versão Android foi incrementada para 2.0.0 (versionCode 67).

## Escopo

Ferramenta de edição do SonLVL Mobile. Não adiciona compatibilidade de jogo Sonic.
""", encoding="utf-8")

status = root / "PORT_STATUS.md"
if status.exists():
    status_text = status.read_text(encoding="utf-8")
    status_text += "\n\n## v2.0.0\n\n- Pincel de Blocks no modo Chunks: selecionar um bloco e pintar células por toque/arraste, preservando flips e solidez.\n"
    status.write_text(status_text, encoding="utf-8")

print("Pincel de Blocks para Chunks aplicado; versão 2.0.0.")
