from pathlib import Path

root = Path("source")

def one(pattern, description):
    matches = list(root.rglob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"{description}: esperado 1 arquivo, encontrado {len(matches)}")
    return matches[0]

workspace = one("EditorWorkspace.cs", "EditorWorkspace")
text = workspace.read_text(encoding="utf-8")
if "public bool UndoPalette()" not in text:
    text = text.replace(
        "    private bool _layoutEditOpen;\n",
        "    private bool _layoutEditOpen;\n"
        "    private readonly Stack<uint[]> _paletteUndo = new();\n"
        "    private readonly Stack<uint[]> _paletteRedo = new();\n"
        "    public bool PaletteDataDirty { get; private set; }\n"
        "    private const int MaxPaletteHistory = 100;\n",
        1)
    old = """    public bool UpdatePaletteColor(int index, uint argb)
    {
        if (index < 0 || index >= ArtPalette.Length) return false;
        uint[] updated = ArtPalette.ToArray(); updated[index] = 0xFF000000u | (argb & 0x00FFFFFFu);
        ArtPalette = updated; SelectedPaletteColorIndex = index; return true;
    }
"""
    new = """    public bool UpdatePaletteColor(int index, uint argb)
    {
        if (index < 0 || index >= ArtPalette.Length) return false;
        uint color = 0xFF000000u | (argb & 0x00FFFFFFu);
        if (ArtPalette[index] == color) return false;
        PushPaletteHistory(_paletteUndo, ArtPalette);
        _paletteRedo.Clear();
        uint[] updated = ArtPalette.ToArray(); updated[index] = color;
        ArtPalette = updated; SelectedPaletteColorIndex = index; PaletteDataDirty = true; return true;
    }
    private static void PushPaletteHistory(Stack<uint[]> history, uint[] palette)
    {
        if (history.Count >= MaxPaletteHistory)
        {
            uint[][] retained = history.Take(MaxPaletteHistory - 1).ToArray();
            history.Clear();
            for (int i = retained.Length - 1; i >= 0; i--) history.Push(retained[i]);
        }
        history.Push(palette.ToArray());
    }
    public bool UndoPalette()
    {
        if (_paletteUndo.Count == 0) return false;
        PushPaletteHistory(_paletteRedo, ArtPalette);
        ArtPalette = _paletteUndo.Pop();
        SelectedPaletteColorIndex = Math.Clamp(SelectedPaletteColorIndex, 0, ArtPalette.Length - 1);
        PaletteDataDirty = true;
        return true;
    }
    public bool RedoPalette()
    {
        if (_paletteRedo.Count == 0) return false;
        PushPaletteHistory(_paletteUndo, ArtPalette);
        ArtPalette = _paletteRedo.Pop();
        SelectedPaletteColorIndex = Math.Clamp(SelectedPaletteColorIndex, 0, ArtPalette.Length - 1);
        PaletteDataDirty = true;
        return true;
    }
    public void MarkPaletteDataSaved() => PaletteDataDirty = false;
"""
    if old not in text:
        raise SystemExit("UpdatePaletteColor: trecho original não encontrado")
    text = text.replace(old, new, 1)
    text = text.replace(
        "        ArtPalette = GenesisArtCodec.CreateDefaultPalette();\n        _collisionProfiles",
        "        ArtPalette = GenesisArtCodec.CreateDefaultPalette();\n"
        "        _paletteUndo.Clear(); _paletteRedo.Clear(); PaletteDataDirty = false;\n"
        "        _collisionProfiles", 1)
    text = text.replace(
        "        ArtPalette = palette is { Length: > 0 } ? palette.ToArray() : GenesisArtCodec.CreateDefaultPalette();\n",
        "        ArtPalette = palette is { Length: > 0 } ? palette.ToArray() : GenesisArtCodec.CreateDefaultPalette();\n"
        "        _paletteUndo.Clear(); _paletteRedo.Clear(); PaletteDataDirty = false;\n", 1)
    text = text.replace(
        "        ArtPixels = null; ScenePixels = null; BackgroundScenePixels = null;\n        _objects.Clear();",
        "        ArtPixels = null; ScenePixels = null; BackgroundScenePixels = null;\n"
        "        ArtPalette = GenesisArtCodec.CreateDefaultPalette();\n"
        "        _paletteUndo.Clear(); _paletteRedo.Clear(); PaletteDataDirty = false; SelectedPaletteColorIndex = -1;\n"
        "        _objects.Clear();", 1)
    workspace.write_text(text, encoding="utf-8")

main = one("MainPage.cs", "MainPage")
text = main.read_text(encoding="utf-8")
text = text.replace(
    "        _workspace.UpdatePaletteColor(index, 0xFF000000u | rgb);\n"
    "        _modeLabel.Text = $\"Cor {index:X2} atualizada • #{rgb:X6}. Exporte a paleta para gravar.\";",
    "        if (!_workspace.UpdatePaletteColor(index, 0xFF000000u | rgb)) return;\n"
    "        _modeLabel.Text = $\"Cor {index:X2} atualizada • #{rgb:X6}. Use Desfazer/Refazer ou exporte a paleta.\";", 1)
text = text.replace(
    "            await Share.Default.RequestAsync(new ShareFileRequest { Title = \"Exportar paleta SonLVL\", File = new ShareFile(path) });",
    "            await Share.Default.RequestAsync(new ShareFileRequest { Title = \"Exportar paleta SonLVL\", File = new ShareFile(path) });\n"
    "            _workspace.MarkPaletteDataSaved();", 1)
text = text.replace(
    "    private Task UndoObjects()\n    {\n        if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.UndoLayout();",
    "    private Task UndoObjects()\n    {\n        if (_workspace.Mode == EditorMode.Palette) _workspace.UndoPalette();\n"
    "        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.UndoLayout();", 1)
text = text.replace(
    "    private Task RedoObjects()\n    {\n        if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.RedoLayout();",
    "    private Task RedoObjects()\n    {\n        if (_workspace.Mode == EditorMode.Palette) _workspace.RedoPalette();\n"
    "        else if (_workspace.Mode is EditorMode.Foreground or EditorMode.Background) _workspace.RedoLayout();", 1)
text = text.replace(
    "• Editor de paleta: toque em uma amostra para selecioná-la; Editar cor aceita RGB hexadecimal RRGGBB. Exportar paleta gera S3K/CRAM, SKC ou SCD PC.\\n",
    "• Editor de paleta: toque em uma amostra para selecioná-la; Editar cor aceita RGB hexadecimal RRGGBB. Desfazer/Refazer mantém até 100 estados; Exportar gera S3K/CRAM, SKC ou SCD PC.\\n", 1)
main.write_text(text, encoding="utf-8")

project = one("SonLVL.Mobile.csproj", "SonLVL.Mobile.csproj")
text = project.read_text(encoding="utf-8")
text = text.replace("<ApplicationDisplayVersion>1.7.0</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>1.8.0</ApplicationDisplayVersion>")
text = text.replace("<ApplicationVersion>64</ApplicationVersion>", "<ApplicationVersion>65</ApplicationVersion>")
project.write_text(text, encoding="utf-8")

status = root / "PORT_STATUS.md"
if status.exists():
    text = status.read_text(encoding="utf-8")
    text = text.replace("v1.7.0 (desenvolvimento)", "v1.8.0 (desenvolvimento)", 1)
    text = text.replace(
        "Novo editor visual de paleta: selecionar amostras, editar RGB e exportar S3K, SKC e SCD PC.",
        "Novo editor visual de paleta: selecionar amostras, editar RGB e exportar S3K, SKC e SCD PC; Desfazer/Refazer com histórico de até 100 estados.", 1)
    text = text.replace("- Undo/Redo de paleta ainda não foi implementado.",
        "- Undo/Redo de paleta implementado na v1.8.0; exportação continua sendo uma ação separada e não reescreve automaticamente o INI.", 1)
    text += "\n\n## v1.8.0\n\n- Implementado histórico Undo/Redo para edição de cores da paleta, integrado aos controles globais existentes.\n- O histórico é limitado a 100 snapshots e é limpo ao carregar nova arte ou projeto.\n- A automação GitHub Actions deve executar os testes e compilar o APK antes de considerar a etapa validada.\n"
    status.write_text(text, encoding="utf-8")

changelog = root / "CHANGELOG-1.8.0.md"
changelog.write_text("""# SonLVL Mobile 1.8.0

## Editor de paleta: histórico de edição

- Desfazer e Refazer agora funcionam também no modo Editor de paleta, usando os botões existentes da interface.
- Cada alteração de cor salva um snapshot independente; o histórico mantém até 100 estados para desfazer e refazer.
- Uma nova edição após desfazer descarta corretamente a trilha de refazer.
- Alterações idênticas não criam entradas inúteis no histórico.
- Carregar outra arte/paleta ou iniciar outro projeto limpa o histórico para impedir que ações antigas alterem o novo conteúdo.
- Exportar a paleta marca a edição como exportada.
- A versão Android foi incrementada para 1.8.0 (versionCode 65).

## Escopo

Esta versão continua focada no editor SonLVL Mobile. Não adiciona implementação de compatibilidade com Sonic.
""", encoding="utf-8")

print("Aplicado histórico Undo/Redo da paleta e versão 1.8.0.")
