from pathlib import Path
import re

root = Path("source")

def one(pattern, label):
    matches = list(root.rglob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"{label}: esperado 1 arquivo, encontrado {len(matches)}")
    return matches[0]

# v2.3 history: turn a continuous brush drag into one atomic undo/redo step.
workspace_path = one("EditorWorkspace.cs", "EditorWorkspace.cs")
workspace = workspace_path.read_text(encoding="utf-8")

if "BeginBlockChunkEditGroup()" not in workspace:
    anchor = "    private const int MaxBlockChunkHistory = 100;\n"
    fields = anchor + """    private bool _blockChunkEditGroupOpen;
    private bool _blockChunkEditGroupChanged;
    private BlockChunkSnapshot? _blockChunkEditGroupSnapshot;

    public void BeginBlockChunkEditGroup()
    {
        if (_blockChunkEditGroupOpen) return;
        _blockChunkEditGroupOpen = true;
        _blockChunkEditGroupChanged = false;
        _blockChunkEditGroupSnapshot = CaptureBlockChunkSnapshot();
    }

    public void EndBlockChunkEditGroup()
    {
        _blockChunkEditGroupOpen = false;
        _blockChunkEditGroupChanged = false;
        _blockChunkEditGroupSnapshot = null;
    }
"""
    if workspace.count(anchor) != 1:
        raise SystemExit("Ponto do histórico de Blocks/Chunks não encontrado")
    workspace = workspace.replace(anchor, fields, 1)

old = """    private void BeginBlockChunkEdit()
    {
        PushBlockChunkSnapshot(_blockChunkUndo, CaptureBlockChunkSnapshot());
        _blockChunkRedo.Clear();
    }
"""
new = """    private void BeginBlockChunkEdit()
    {
        if (_blockChunkEditGroupOpen)
        {
            if (!_blockChunkEditGroupChanged)
            {
                if (_blockChunkEditGroupSnapshot is not null)
                    PushBlockChunkSnapshot(_blockChunkUndo, _blockChunkEditGroupSnapshot);
                _blockChunkRedo.Clear();
                _blockChunkEditGroupChanged = true;
            }
            return;
        }
        PushBlockChunkSnapshot(_blockChunkUndo, CaptureBlockChunkSnapshot());
        _blockChunkRedo.Clear();
    }
"""
if new not in workspace:
    if workspace.count(old) != 1:
        raise SystemExit("BeginBlockChunkEdit não encontrado de forma única")
    workspace = workspace.replace(old, new, 1)

# Duplicate and delete operations preserve valid chunk references.
if "public int DuplicateBlock(int index)" not in workspace:
    anchor = """    public int AddChunk()
    {
        BeginBlockChunkEdit();
        _chunks.Add(Enumerable.Range(0, 64).Select(_ => new ChunkBlockEntry(0, false, false, 0, 0)).ToArray());
        BlockChunkDataDirty = true;
        SelectedChunkIndex = _chunks.Count - 1; SelectedChunkCellIndex = 0;
        return _chunks.Count - 1;
    }
"""
    methods = anchor + """
    public int DuplicateBlock(int index)
    {
        if (index < 0 || index >= _blocks.Count) return -1;
        BeginBlockChunkEdit();
        _blocks.Add(_blocks[index]);
        SelectedBlockIndex = _blocks.Count - 1;
        BlockChunkDataDirty = true;
        return SelectedBlockIndex;
    }

    public bool RemoveBlock(int index)
    {
        if (_blocks.Count <= 1 || index < 0 || index >= _blocks.Count) return false;
        BeginBlockChunkEdit();
        _blocks.RemoveAt(index);
        for (int c = 0; c < _chunks.Count; c++)
        for (int i = 0; i < _chunks[c].Length; i++)
        {
            ChunkBlockEntry entry = _chunks[c][i];
            int block = entry.Block;
            int remapped = block == index ? 0 : block > index ? block - 1 : block;
            if (remapped != block) _chunks[c][i] = entry with { Block = (ushort)remapped };
        }
        if (SelectedBlockIndex == index) SelectedBlockIndex = Math.Min(index, _blocks.Count - 1);
        else if (SelectedBlockIndex > index) SelectedBlockIndex--;
        BlockChunkDataDirty = true;
        return true;
    }

    public int DuplicateChunk(int index)
    {
        if (index < 0 || index >= _chunks.Count) return -1;
        BeginBlockChunkEdit();
        _chunks.Add(_chunks[index].ToArray());
        SelectedChunkIndex = _chunks.Count - 1;
        SelectedChunkCellIndex = Math.Clamp(SelectedChunkCellIndex, 0, 63);
        BlockChunkDataDirty = true;
        return SelectedChunkIndex;
    }

    public bool RemoveChunk(int index)
    {
        if (_chunks.Count <= 1 || index < 0 || index >= _chunks.Count) return false;
        BeginBlockChunkEdit();
        _chunks.RemoveAt(index);
        if (SelectedChunkIndex == index) SelectedChunkIndex = Math.Min(index, _chunks.Count - 1);
        else if (SelectedChunkIndex > index) SelectedChunkIndex--;
        if (SelectedChunkIndex < 0) SelectedChunkCellIndex = -1;
        BlockChunkDataDirty = true;
        return true;
    }
"""
    if workspace.count(anchor) != 1:
        raise SystemExit("Método AddChunk não encontrado de forma única")
    workspace = workspace.replace(anchor, methods, 1)

workspace_path.write_text(workspace, encoding="utf-8")

# Group all cell updates from one pointer gesture into one history item.
main_path = one("MainPage.cs", "MainPage.cs")
main = main_path.read_text(encoding="utf-8")

old = """            if (_workspace.Mode == EditorMode.Chunks)
            {
                _paintingChunk = _workspace.SelectedBlockIndex >= 0;
                SelectChunkCellAt(touch.X, touch.Y);
                if (_paintingChunk) PaintChunkAt(touch.X, touch.Y);
                return;
            }
"""
new = """            if (_workspace.Mode == EditorMode.Chunks)
            {
                _paintingChunk = _workspace.SelectedBlockIndex >= 0;
                if (_paintingChunk) _workspace.BeginBlockChunkEditGroup();
                SelectChunkCellAt(touch.X, touch.Y);
                if (_paintingChunk) PaintChunkAt(touch.X, touch.Y);
                return;
            }
"""
if new not in main:
    if main.count(old) != 1:
        raise SystemExit("Início do pincel não encontrado de forma única")
    main = main.replace(old, new, 1)

old = """            bool changed = _paintingLayout;
            _paintingChunk = false;
            _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue;
"""
new = """            bool changed = _paintingLayout;
            if (_paintingChunk) _workspace.EndBlockChunkEditGroup();
            _paintingChunk = false;
            _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue;
"""
if new not in main:
    if main.count(old) != 1:
        raise SystemExit("Fim do pincel não encontrado de forma única")
    main = main.replace(old, new, 1)

old = """        _canvas.CancelInteraction += (_, _) => { _rectangleSelecting = false; _workspace.CancelRectangleSelection(); _paintingChunk = false; _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue; _canvas.Invalidate(); };
"""
new = """        _canvas.CancelInteraction += (_, _) => { _rectangleSelecting = false; _workspace.CancelRectangleSelection(); if (_paintingChunk) _workspace.EndBlockChunkEditGroup(); _paintingChunk = false; _paintingLayout = false; _workspace.EndLayoutEdit(); _lastPaintCellX = _lastPaintCellY = int.MinValue; _canvas.Invalidate(); };
"""
if new not in main:
    if main.count(old) != 1:
        raise SystemExit("Cancelamento do pincel não encontrado de forma única")
    main = main.replace(old, new, 1)

# Add duplicate/remove actions alongside the existing create action.
button = '        modes.Add(MakeButton("Novo bloco/chunk", AddChunkBlock));\n'
buttons = button + '''        modes.Add(MakeButton("Duplicar bloco/chunk", DuplicateChunkBlock));
        modes.Add(MakeButton("Remover bloco/chunk", RemoveChunkBlock));
'''
if 'MakeButton("Duplicar bloco/chunk"' not in main:
    if main.count(button) != 1:
        raise SystemExit("Botão Novo bloco/chunk não encontrado de forma única")
    main = main.replace(button, buttons, 1)

method_anchor = "    private void PaintLayoutAt(float screenX, float screenY)\n"
methods = """    private async Task DuplicateChunkBlock()
    {
        if (_workspace.Mode == EditorMode.Blocks)
        {
            int index = _workspace.DuplicateBlock(_workspace.SelectedBlockIndex);
            if (index < 0) { await DisplayAlert("Duplicar bloco", "Selecione um bloco primeiro.", "OK"); return; }
            _modeLabel.Text = $"Bloco duplicado • índice {index:X3}";
        }
        else if (_workspace.Mode == EditorMode.Chunks)
        {
            int index = _workspace.DuplicateChunk(_workspace.SelectedChunkIndex);
            if (index < 0) { await DisplayAlert("Duplicar chunk", "Selecione um chunk primeiro.", "OK"); return; }
            _modeLabel.Text = $"Chunk duplicado • índice {index:X2}";
        }
        else
        {
            await DisplayAlert("Duplicar", "Selecione o modo Blocos ou Chunks.", "OK");
            return;
        }
        _canvas.Invalidate();
    }

    private async Task RemoveChunkBlock()
    {
        if (_workspace.Mode == EditorMode.Blocks)
        {
            int selected = _workspace.SelectedBlockIndex;
            if (selected < 0) { await DisplayAlert("Remover bloco", "Selecione um bloco primeiro.", "OK"); return; }
            bool confirm = await DisplayAlert("Remover bloco", $"Remover o bloco {selected:X3}? Células que o utilizam serão redirecionadas ao bloco 000.", "Remover", "Cancelar");
            if (!confirm) return;
            if (!_workspace.RemoveBlock(selected))
            {
                await DisplayAlert("Remover bloco", "É necessário manter pelo menos um bloco.", "OK");
                return;
            }
        }
        else if (_workspace.Mode == EditorMode.Chunks)
        {
            int selected = _workspace.SelectedChunkIndex;
            if (selected < 0) { await DisplayAlert("Remover chunk", "Selecione um chunk primeiro.", "OK"); return; }
            bool confirm = await DisplayAlert("Remover chunk", $"Remover o chunk {selected:X2}?", "Remover", "Cancelar");
            if (!confirm) return;
            if (!_workspace.RemoveChunk(selected))
            {
                await DisplayAlert("Remover chunk", "É necessário manter pelo menos um chunk.", "OK");
                return;
            }
        }
        else
        {
            await DisplayAlert("Remover", "Selecione o modo Blocos ou Chunks.", "OK");
            return;
        }
        _canvas.Invalidate();
    }

"""
if "private async Task DuplicateChunkBlock()" not in main:
    if main.count(method_anchor) != 1:
        raise SystemExit("Ponto de inserção dos métodos duplicar/remover não encontrado")
    main = main.replace(method_anchor, methods + method_anchor, 1)

main_path.write_text(main, encoding="utf-8")

# Version 2.4.0 / Android versionCode 71.
project = one("SonLVL.Mobile.csproj", "SonLVL.Mobile.csproj")
csproj = project.read_text(encoding="utf-8")
csproj, vc = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>",
                     "<ApplicationDisplayVersion>2.4.0</ApplicationDisplayVersion>", csproj, count=1)
csproj, ac = re.subn(r"<ApplicationVersion>\\d+</ApplicationVersion>",
                     "<ApplicationVersion>71</ApplicationVersion>", csproj, count=1)
if vc != 1 or ac != 1:
    raise SystemExit("Campos de versão Android não encontrados")
project.write_text(csproj, encoding="utf-8")

(root / "CHANGELOG-2.4.0.md").write_text("""# SonLVL Mobile 2.4.0

## Edição de Blocks e Chunks

- Um arrasto completo do pincel em Chunks agora gera uma única operação de Undo/Redo, em vez de uma operação por célula.
- Toques sem alteração não criam entradas vazias no histórico.
- É possível duplicar o Block selecionado, preservando seus quatro tiles.
- É possível duplicar o Chunk selecionado, copiando suas 64 células e atributos.
- É possível remover Blocks; células que apontavam para o Block removido passam a apontar para o Block 000, e índices superiores são ajustados.
- É possível remover Chunks; a seleção é ajustada para o índice válido mais próximo.
- O editor impede remover o último Block ou Chunk para evitar deixar o catálogo vazio.
- Remoções pedem confirmação antes de alterar os dados.
- Todas as operações são integradas ao histórico Undo/Redo.
- Versão Android 2.4.0 (versionCode 71).
""", encoding="utf-8")

status = root / "PORT_STATUS.md"
if status.exists():
    s = status.read_text(encoding="utf-8")
    s += "\n\n## v2.4.0\n\n- Histórico por gesto do pincel de Chunks; duplicação e remoção de Blocks/Chunks com remapeamento seguro dos índices e Undo/Redo.\n"
    status.write_text(s, encoding="utf-8")

print("Ferramentas de Blocks/Chunks e histórico por gesto aplicados; versão 2.4.0.")
