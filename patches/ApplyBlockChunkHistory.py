from pathlib import Path

root = Path("source")

def one(pattern, label):
    matches = list(root.rglob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"{label}: esperado 1 arquivo, encontrado {len(matches)}")
    return matches[0]

workspace_path = one("EditorWorkspace.cs", "EditorWorkspace.cs")
workspace = workspace_path.read_text(encoding="utf-8")

if "UndoBlockChunkData()" not in workspace:
    anchor = "    private readonly List<ChunkBlockEntry[]> _chunks = new();\n"
    addition = anchor + """    private sealed record BlockChunkSnapshot(BlockPattern[] Blocks, ChunkBlockEntry[][] Chunks);
    private readonly Stack<BlockChunkSnapshot> _blockChunkUndo = new();
    private readonly Stack<BlockChunkSnapshot> _blockChunkRedo = new();
    private const int MaxBlockChunkHistory = 100;

    private BlockChunkSnapshot CaptureBlockChunkSnapshot() =>
        new(_blocks.ToArray(), _chunks.Select(chunk => chunk.ToArray()).ToArray());

    private static void PushBlockChunkSnapshot(Stack<BlockChunkSnapshot> history, BlockChunkSnapshot snapshot)
    {
        if (history.Count >= MaxBlockChunkHistory)
        {
            BlockChunkSnapshot[] retained = history.ToArray().Reverse().TakeLast(MaxBlockChunkHistory - 1).ToArray();
            history.Clear();
            foreach (BlockChunkSnapshot item in retained) history.Push(item);
        }
        history.Push(snapshot);
    }

    private void BeginBlockChunkEdit()
    {
        PushBlockChunkSnapshot(_blockChunkUndo, CaptureBlockChunkSnapshot());
        _blockChunkRedo.Clear();
    }

    private void RestoreBlockChunkSnapshot(BlockChunkSnapshot snapshot)
    {
        _blocks.Clear();
        _blocks.AddRange(snapshot.Blocks);
        _chunks.Clear();
        _chunks.AddRange(snapshot.Chunks.Select(chunk => chunk.ToArray()));
        SelectedBlockIndex = Math.Clamp(SelectedBlockIndex, -1, _blocks.Count - 1);
        SelectedChunkIndex = Math.Clamp(SelectedChunkIndex, -1, _chunks.Count - 1);
        SelectedChunkCellIndex = Math.Clamp(SelectedChunkCellIndex, -1, 63);
        BlockChunkDataDirty = true;
    }

    public bool UndoBlockChunkData()
    {
        if (_blockChunkUndo.Count == 0) return false;
        PushBlockChunkSnapshot(_blockChunkRedo, CaptureBlockChunkSnapshot());
        RestoreBlockChunkSnapshot(_blockChunkUndo.Pop());
        return true;
    }

    public bool RedoBlockChunkData()
    {
        if (_blockChunkRedo.Count == 0) return false;
        PushBlockChunkSnapshot(_blockChunkUndo, CaptureBlockChunkSnapshot());
        RestoreBlockChunkSnapshot(_blockChunkRedo.Pop());
        return true;
    }
"""
    if workspace.count(anchor) != 1:
        raise SystemExit("Campo _chunks não encontrado de forma única")
    workspace = workspace.replace(anchor, addition, 1)

    old = """        _blocks.Clear(); _blocks.AddRange(blocks);
        _chunks.Clear(); _chunks.AddRange(chunks.Select(x => x.ToArray()));
        BlockChunkDataDirty = false;
"""
    new = """        _blocks.Clear(); _blocks.AddRange(blocks);
        _chunks.Clear(); _chunks.AddRange(chunks.Select(x => x.ToArray()));
        _blockChunkUndo.Clear(); _blockChunkRedo.Clear();
        BlockChunkDataDirty = false;
"""
    if workspace.count(old) != 1:
        raise SystemExit("SetBlockChunkData não encontrado")
    workspace = workspace.replace(old, new, 1)

    old = """    public void UpdateBlock(int index, BlockPattern value)
    { if (index >= 0 && index < _blocks.Count) { _blocks[index] = value; BlockChunkDataDirty = true; } }
"""
    new = """    public void UpdateBlock(int index, BlockPattern value)
    {
        if (index < 0 || index >= _blocks.Count || _blocks[index] == value) return;
        BeginBlockChunkEdit();
        _blocks[index] = value;
        BlockChunkDataDirty = true;
    }
"""
    if workspace.count(old) != 1:
        raise SystemExit("UpdateBlock não encontrado")
    workspace = workspace.replace(old, new, 1)

    old = """    public int AddBlock()
    {
        var empty = new TilePattern(0, false, false, 0, false);
"""
    new = """    public int AddBlock()
    {
        BeginBlockChunkEdit();
        var empty = new TilePattern(0, false, false, 0, false);
"""
    if workspace.count(old) != 1:
        raise SystemExit("AddBlock não encontrado")
    workspace = workspace.replace(old, new, 1)

    old = """    public int AddChunk()
    {
        _chunks.Add(Enumerable.Range(0, 64).Select(_ => new ChunkBlockEntry(0, false, false, 0, 0)).ToArray());
"""
    new = """    public int AddChunk()
    {
        BeginBlockChunkEdit();
        _chunks.Add(Enumerable.Range(0, 64).Select(_ => new ChunkBlockEntry(0, false, false, 0, 0)).ToArray());
"""
    if workspace.count(old) != 1:
        raise SystemExit("AddChunk não encontrado")
    workspace = workspace.replace(old, new, 1)

    old = """    public void UpdateChunkCell(int chunkIndex, int cellIndex, ChunkBlockEntry value)
    {
        if (chunkIndex >= 0 && chunkIndex < _chunks.Count && cellIndex >= 0 && cellIndex < 64)
        { _chunks[chunkIndex][cellIndex] = value; SelectedChunkIndex = chunkIndex; SelectedChunkCellIndex = cellIndex; BlockChunkDataDirty = true; }
    }
"""
    new = """    public void UpdateChunkCell(int chunkIndex, int cellIndex, ChunkBlockEntry value)
    {
        if (chunkIndex < 0 || chunkIndex >= _chunks.Count || cellIndex < 0 || cellIndex >= 64) return;
        if (_chunks[chunkIndex][cellIndex] == value) return;
        BeginBlockChunkEdit();
        _chunks[chunkIndex][cellIndex] = value;
        SelectedChunkIndex = chunkIndex;
        SelectedChunkCellIndex = cellIndex;
        BlockChunkDataDirty = true;
    }
"""
    if workspace.count(old) != 1:
        raise SystemExit("UpdateChunkCell não encontrado")
    workspace = workspace.replace(old, new, 1)

    old = """        _blocks.Clear(); _chunks.Clear();
        BlocksSavePath = ChunksSavePath = null; BlocksCompression = ChunksCompression = "Uncompressed"; BlockChunkDataDirty = false;
"""
    new = """        _blocks.Clear(); _chunks.Clear();
        _blockChunkUndo.Clear(); _blockChunkRedo.Clear();
        BlocksSavePath = ChunksSavePath = null; BlocksCompression = ChunksCompression = "Uncompressed"; BlockChunkDataDirty = false;
"""
    if workspace.count(old) != 1:
        raise SystemExit("Limpeza de Blocks/Chunks em ClearLevelData não encontrada")
    workspace = workspace.replace(old, new, 1)

    workspace_path.write_text(workspace, encoding="utf-8")

main_path = one("MainPage.cs", "MainPage.cs")
main = main_path.read_text(encoding="utf-8")
old = """    private Task UndoObjects()
    {
        if (_workspace.Mode == EditorMode.Palette) _workspace.UndoPalette();
        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.UndoLayout();
"""
new = """    private Task UndoObjects()
    {
        if (_workspace.Mode == EditorMode.Palette) _workspace.UndoPalette();
        else if (_workspace.Mode is EditorMode.Blocks or EditorMode.Chunks) _workspace.UndoBlockChunkData();
        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.UndoLayout();
"""
if old not in main:
    # Accept the previous patch's alternative whitespace only if the method is still unambiguous.
    old = """    private Task UndoObjects()
    {
        if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.UndoLayout();
"""
    new = """    private Task UndoObjects()
    {
        if (_workspace.Mode is EditorMode.Blocks or EditorMode.Chunks) _workspace.UndoBlockChunkData();
        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.UndoLayout();
"""
    if old not in main:
        raise SystemExit("Roteamento UndoObjects não encontrado")
main = main.replace(old, new, 1)

old = """    private Task RedoObjects()
    {
        if (_workspace.Mode == EditorMode.Palette) _workspace.RedoPalette();
        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.RedoLayout();
"""
new = """    private Task RedoObjects()
    {
        if (_workspace.Mode == EditorMode.Palette) _workspace.RedoPalette();
        else if (_workspace.Mode is EditorMode.Blocks or EditorMode.Chunks) _workspace.RedoBlockChunkData();
        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.RedoLayout();
"""
if old not in main:
    old = """    private Task RedoObjects()
    {
        if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.RedoLayout();
"""
    new = """    private Task RedoObjects()
    {
        if (_workspace.Mode is EditorMode.Blocks or EditorMode.Chunks) _workspace.RedoBlockChunkData();
        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.RedoLayout();
"""
    if old not in main:
        raise SystemExit("Roteamento RedoObjects não encontrado")
main = main.replace(old, new, 1)

main_path.write_text(main, encoding="utf-8")

project = one("SonLVL.Mobile.csproj", "SonLVL.Mobile.csproj")
csproj = project.read_text(encoding="utf-8")
csproj = csproj.replace("<ApplicationDisplayVersion>2.2.0</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.3.0</ApplicationDisplayVersion>")
csproj = csproj.replace("<ApplicationVersion>69</ApplicationVersion>", "<ApplicationVersion>70</ApplicationVersion>")
project.write_text(csproj, encoding="utf-8")

(root / "CHANGELOG-2.3.0.md").write_text("""# SonLVL Mobile 2.3.0

## Histórico Undo/Redo para Blocks e Chunks

- Os botões globais Desfazer e Refazer agora controlam alterações feitas nos modos Blocks e Chunks.
- O histórico preserva snapshots completos de Blocks e Chunks, incluindo os quatro tiles de cada bloco e os 64 registros de cada chunk.
- Alterações de células, pintura com o pincel, edição de tiles e criação de novos Blocks/Chunks podem ser desfeitas e refeitas.
- O histórico mantém até 100 estados; uma nova edição depois de desfazer limpa a trilha de refazer.
- Alterações sem efeito não geram entradas de histórico.
- Carregar novos dados ou limpar o projeto zera o histórico para evitar misturar projetos.
- Undo/Redo marca os dados como modificados para exigir nova exportação.
- A versão Android foi incrementada para 2.3.0 (versionCode 70).
""", encoding="utf-8")

print("Histórico Undo/Redo de Blocks e Chunks aplicado; versão 2.3.0.")
