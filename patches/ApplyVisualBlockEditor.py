from pathlib import Path

root = Path("source")

def one_file(pattern, label):
    files = list(root.rglob(pattern))
    if len(files) != 1:
        raise SystemExit(f"{label}: esperado 1 arquivo, encontrado {len(files)}")
    return files[0]

# Workspace: mantém o slot visual selecionado junto ao bloco ativo.
workspace_path = one_file("EditorWorkspace.cs", "EditorWorkspace.cs")
workspace = workspace_path.read_text(encoding="utf-8")
if "SelectedBlockTileIndex" not in workspace:
    old = "    public int SelectedBlockIndex { get; private set; } = -1;\n"
    new = old + "    public int SelectedBlockTileIndex { get; private set; } = -1;\n"
    if workspace.count(old) != 1:
        raise SystemExit("Campo SelectedBlockIndex não encontrado de forma única")
    workspace = workspace.replace(old, new, 1)

    old = "    public void SelectBlock(int index) => SelectedBlockIndex = index >= 0 && index < _blocks.Count ? index : -1;\n"
    new = """    public void SelectBlock(int index)
    {
        SelectedBlockIndex = index >= 0 && index < _blocks.Count ? index : -1;
        SelectedBlockTileIndex = SelectedBlockIndex >= 0 ? 0 : -1;
    }
    public void SelectBlockTile(int index) => SelectedBlockTileIndex = index >= 0 && index < 4 ? index : -1;
"""
    if workspace.count(old) != 1:
        raise SystemExit("Método SelectBlock não encontrado de forma única")
    workspace = workspace.replace(old, new, 1)
    workspace_path.write_text(workspace, encoding="utf-8")

# MainPage: toque diretamente em um dos quatro quadrantes do bloco para escolher o tile.
main_path = one_file("MainPage.cs", "MainPage.cs")
main = main_path.read_text(encoding="utf-8")
old = """        _workspace.SelectBlock(index);
        _modeLabel.Text = $"Bloco {index:X3} selecionado • toque em Editar célula para modificar seus tiles.";
        _canvas.Invalidate();
"""
new = """        _workspace.SelectBlock(index);
        float localX = x % cardStepX;
        float localY = y % cardStepY;
        if (localX < 36f && localY < 36f)
        {
            int tileSlot = (localY >= 18f ? 2 : 0) + (localX >= 18f ? 1 : 0);
            _workspace.SelectBlockTile(tileSlot);
            string[] tileNames = { "superior esquerdo", "superior direito", "inferior esquerdo", "inferior direito" };
            _modeLabel.Text = $"Bloco {index:X3} • tile {tileSlot + 1} ({tileNames[tileSlot]}) selecionado • Editar célula para alterar.";
        }
        else
        {
            _workspace.SelectBlockTile(-1);
            _modeLabel.Text = $"Bloco {index:X3} selecionado • toque em um dos quatro tiles para selecioná-lo.";
        }
        _canvas.Invalidate();
"""
if main.count(old) != 1:
    raise SystemExit("Trecho de seleção do bloco não encontrado de forma única")
main = main.replace(old, new, 1)

# Ao editar, usa o quadrante tocado diretamente; o menu continua disponível se nenhum tile foi selecionado.
old = """                string? tileChoice = await DisplayActionSheet($"Bloco {index} • escolher tile", "Cancelar", null,
                    $"1 • Superior esquerdo ({tiles[0].Tile:X3})", $"2 • Superior direito ({tiles[1].Tile:X3})",
                    $"3 • Inferior esquerdo ({tiles[2].Tile:X3})", $"4 • Inferior direito ({tiles[3].Tile:X3})", "Editar os quatro tiles");
                if (tileChoice is null || tileChoice == "Cancelar") return;
                int[] slots = { 0, 1, 2, 3 };
                if (tileChoice == "Editar os quatro tiles")
                {
                    slots = new[] { 0, 1, 2, 3 };
                }
                else
                {
                    int selectedSlot = Array.FindIndex(new[] { 0, 1, 2, 3 }, i => tileChoice.StartsWith($"{i + 1} •", StringComparison.Ordinal));
                    if (selectedSlot < 0) return;
                    slots = new[] { selectedSlot };
                }
"""
new = """                int selectedSlot = _workspace.SelectedBlockTileIndex;
                int[] slots;
                if (selectedSlot >= 0 && selectedSlot < 4)
                {
                    slots = new[] { selectedSlot };
                }
                else
                {
                    string? tileChoice = await DisplayActionSheet($"Bloco {index} • escolher tile", "Cancelar", null,
                        $"1 • Superior esquerdo ({tiles[0].Tile:X3})", $"2 • Superior direito ({tiles[1].Tile:X3})",
                        $"3 • Inferior esquerdo ({tiles[2].Tile:X3})", $"4 • Inferior direito ({tiles[3].Tile:X3})", "Editar os quatro tiles");
                    if (tileChoice is null || tileChoice == "Cancelar") return;
                    if (tileChoice == "Editar os quatro tiles")
                    {
                        slots = new[] { 0, 1, 2, 3 };
                    }
                    else
                    {
                        selectedSlot = Array.FindIndex(new[] { 0, 1, 2, 3 }, i => tileChoice.StartsWith($"{i + 1} •", StringComparison.Ordinal));
                        if (selectedSlot < 0) return;
                        slots = new[] { selectedSlot };
                    }
                }
"""
if main.count(old) != 1:
    raise SystemExit("Fluxo de seleção de tile para edição não encontrado")
main = main.replace(old, new, 1)

guide_old = '"• Blocos/Chunks: use Editar célula para alterar um dos registros carregados. Os índices são hexadecimais quando indicado.\\n" +'
guide_new = '"• Blocos: toque diretamente em um dos quatro quadrantes do bloco para selecionar o tile; o contorno amarelo indica o tile ativo. Use Editar célula para modificá-lo.\\n" +\n            "• Chunks: toque em uma célula para selecioná-la; use o pincel de Blocks para pintar várias células arrastando.\\n" +'
if guide_old in main:
    main = main.replace(guide_old, guide_new, 1)

main_path.write_text(main, encoding="utf-8")

# Desenha um contorno específico sobre o tile selecionado no catálogo.
drawable_path = one_file("PixelCanvasDrawable.cs", "PixelCanvasDrawable.cs")
drawable = drawable_path.read_text(encoding="utf-8")
old = """            if (workspace.SelectedBlockIndex == i)
            {
                canvas.StrokeColor = Color.FromArgb("#55A8FF"); canvas.StrokeSize = 2;
                canvas.DrawRectangle(x - 2, y - 2, cardW + 4, cardH + 2);
            }
"""
new = """            if (workspace.SelectedBlockIndex == i)
            {
                canvas.StrokeColor = Color.FromArgb("#55A8FF"); canvas.StrokeSize = 2;
                canvas.DrawRectangle(x - 2, y - 2, cardW + 4, cardH + 2);
                int selectedTile = workspace.SelectedBlockTileIndex;
                if (selectedTile >= 0 && selectedTile < 4)
                {
                    float tileX = x + (selectedTile % 2) * cell;
                    float tileY = y + (selectedTile / 2) * cell;
                    canvas.StrokeColor = Color.FromArgb("#FFD166");
                    canvas.StrokeSize = 2.5f;
                    canvas.DrawRectangle(tileX + 1, tileY + 1, cell - 3, cell - 3);
                }
            }
"""
if "workspace.SelectedBlockTileIndex" not in drawable:
    if drawable.count(old) != 1:
        raise SystemExit("Contorno de bloco selecionado não encontrado")
    drawable = drawable.replace(old, new, 1)
    drawable_path.write_text(drawable, encoding="utf-8")

# Atualiza versão e changelog.
projects = list(root.rglob("SonLVL.Mobile.csproj"))
if len(projects) != 1:
    raise SystemExit(f"csproj: esperado 1, encontrado {len(projects)}")
project = projects[0]
csproj = project.read_text(encoding="utf-8")
csproj = csproj.replace("<ApplicationDisplayVersion>2.0.0</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>2.1.0</ApplicationDisplayVersion>")
csproj = csproj.replace("<ApplicationVersion>67</ApplicationVersion>", "<ApplicationVersion>68</ApplicationVersion>")
project.write_text(csproj, encoding="utf-8")

(root / "CHANGELOG-2.1.0.md").write_text("""# SonLVL Mobile 2.1.0

## Editor visual de tiles dos Blocks

- Os quatro tiles de cada Block podem ser selecionados diretamente no catálogo visual.
- O tile ativo recebe um contorno amarelo, enquanto o bloco selecionado mantém o contorno azul.
- O comando Editar célula abre a edição diretamente para o tile tocado, sem exigir a escolha em uma lista.
- Se nenhum quadrante estiver selecionado, o menu anterior continua disponível, incluindo edição dos quatro tiles.
- A edição preserva os demais três tiles do bloco.
- A versão Android foi incrementada para 2.1.0 (versionCode 68).

## Escopo

Melhoria do editor SonLVL Mobile. Não adiciona compatibilidade de jogo Sonic.
""", encoding="utf-8")

print("Editor visual de tiles aplicado; versão 2.1.0.")
