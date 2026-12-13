from pathlib import Path

root = Path("source")

def one(pattern, label):
    matches = list(root.rglob(pattern))
    if len(matches) != 1:
        raise SystemExit(f"{label}: esperado 1 arquivo, encontrado {len(matches)}")
    return matches[0]

# Atalhos de edição não destrutiva para a célula de Chunk selecionada.
main_path = one("MainPage.cs", "MainPage.cs")
main = main_path.read_text(encoding="utf-8")

button_anchor = '        modes.Add(MakeButton("Editar célula", EditSelectedData));\n'
button_add = button_anchor + '''        modes.Add(MakeButton("Flip X", () => { ToggleChunkFlipX(); return Task.CompletedTask; }));
        modes.Add(MakeButton("Flip Y", () => { ToggleChunkFlipY(); return Task.CompletedTask; }));
        modes.Add(MakeButton("Solidez 1", () => { CycleChunkSolidity1(); return Task.CompletedTask; }));
        modes.Add(MakeButton("Solidez 2", () => { CycleChunkSolidity2(); return Task.CompletedTask; }));
'''
if "MakeButton(\"Flip X\", ToggleChunkFlipX)" not in main:
    if main.count(button_anchor) != 1:
        raise SystemExit("Botão Editar célula não encontrado de forma única")
    main = main.replace(button_anchor, button_add, 1)

method_anchor = "    private void SelectPaletteColorAt(float screenX, float screenY)\n"
methods = '''    private bool TryGetSelectedChunkCell(out int chunkIndex, out int cellIndex, out ChunkBlockEntry entry)
    {
        chunkIndex = _workspace.SelectedChunkIndex;
        cellIndex = _workspace.SelectedChunkCellIndex;
        entry = default;
        if (_workspace.Mode != EditorMode.Chunks || chunkIndex < 0 ||
            chunkIndex >= _workspace.Chunks.Count || cellIndex < 0 || cellIndex >= 64)
        {
            _modeLabel.Text = "Selecione uma célula na grade de Chunks primeiro.";
            return false;
        }
        entry = _workspace.Chunks[chunkIndex][cellIndex];
        return true;
    }

    private void UpdateSelectedChunkCell(ChunkBlockEntry value, string action)
    {
        if (!TryGetSelectedChunkCell(out int ci, out int cell, out _)) return;
        _workspace.UpdateChunkCell(ci, cell, value);
        _modeLabel.Text = $"Chunk {ci:X2} • célula {cell:X2} • bloco {value.Block:X3} • Flip {(value.XFlip ? "X" : "-")}{(value.YFlip ? "Y" : "-")} • solidez {value.Solidity1}/{value.Solidity2} • {action}";
        _canvas.Invalidate();
    }

    private void ToggleChunkFlipX()
    {
        if (TryGetSelectedChunkCell(out _, out _, out ChunkBlockEntry entry))
            UpdateSelectedChunkCell(entry with { XFlip = !entry.XFlip }, "Flip X alternado");
    }

    private void ToggleChunkFlipY()
    {
        if (TryGetSelectedChunkCell(out _, out _, out ChunkBlockEntry entry))
            UpdateSelectedChunkCell(entry with { YFlip = !entry.YFlip }, "Flip Y alternado");
    }

    private void CycleChunkSolidity1()
    {
        if (TryGetSelectedChunkCell(out _, out _, out ChunkBlockEntry entry))
            UpdateSelectedChunkCell(entry with { Solidity1 = (byte)((entry.Solidity1 + 1) % 4) }, "Solidez 1 alterada");
    }

    private void CycleChunkSolidity2()
    {
        if (TryGetSelectedChunkCell(out _, out _, out ChunkBlockEntry entry))
            UpdateSelectedChunkCell(entry with { Solidity2 = (byte)((entry.Solidity2 + 1) % 4) }, "Solidez 2 alterada");
    }

'''
if "private void ToggleChunkFlipX()" not in main:
    if main.count(method_anchor) != 1:
        raise SystemExit("Ponto de inserção dos atalhos de Chunk não encontrado")
    main = main.replace(method_anchor, methods + method_anchor, 1)

select_old = '''        ChunkBlockEntry entry = _workspace.Chunks[chunkIndex][cellIndex];
        _modeLabel.Text = $"Chunk {chunkIndex:X2} • célula {cellIndex:X2} • bloco {entry.Block:X3} • solidez {entry.Solidity1}/{entry.Solidity2}";
'''
select_new = '''        ChunkBlockEntry entry = _workspace.Chunks[chunkIndex][cellIndex];
        _modeLabel.Text = $"Chunk {chunkIndex:X2} • célula {cellIndex:X2} (linha {cellIndex / 8 + 1}, coluna {cellIndex % 8 + 1}) • bloco {entry.Block:X3} • Flip {(entry.XFlip ? "X" : "-")}{(entry.YFlip ? "Y" : "-")} • solidez {entry.Solidity1}/{entry.Solidity2}";
'''
if select_new not in main:
    if main.count(select_old) != 1:
        raise SystemExit("Texto de seleção da célula de Chunk não encontrado")
    main = main.replace(select_old, select_new, 1)

main_path.write_text(main, encoding="utf-8")

# Grade de Chunk: bordas de células, identificador curto e indicadores de flips/solidez.
drawable_path = one("PixelCanvasDrawable.cs", "PixelCanvasDrawable.cs")
drawable = drawable_path.read_text(encoding="utf-8")
start = drawable.find("    private void DrawChunkCatalog(")
end = drawable.find("    private static Color TileColor(", start)
if start < 0 or end < 0:
    raise SystemExit("Limites de DrawChunkCatalog não encontrados")
new_method = '''    private void DrawChunkCatalog(ICanvas canvas, float left, float top, float right, float bottom)
    {
        if (workspace.Chunks.Count == 0) return;
        int index = workspace.SelectedChunkIndex >= 0 ? workspace.SelectedChunkIndex : 0;
        if (index >= workspace.Chunks.Count) return;
        const float cell = 28f;
        ChunkBlockEntry[] chunk = workspace.Chunks[index];
        for (int i = 0; i < 64; i++)
        {
            float x = (i % 8) * cell, y = (i / 8) * cell;
            if (x + cell < left || x > right || y + cell < top || y > bottom) continue;
            ChunkBlockEntry entry = chunk[i];
            if (workspace.ArtPixels is { } art && workspace.ArtPalette.Length > 0 && entry.Block < workspace.Blocks.Count)
                DrawBlockPreview(canvas, art, workspace.ArtPalette, workspace.Blocks[entry.Block], x, y, cell - 1, entry.XFlip, entry.YFlip);
            else
            {
                canvas.FillColor = TileColor(entry.Block);
                canvas.FillRectangle(x, y, cell - 1, cell - 1);
            }

            canvas.StrokeColor = Color.FromArgb("#687789");
            canvas.StrokeSize = 0.6f;
            canvas.DrawRectangle(x, y, cell, cell);

            canvas.FillColor = Color.FromArgb("#B0000000");
            canvas.FillRectangle(x + 1, y + 1, 17, 9);
            canvas.FontColor = Colors.White;
            canvas.FontSize = 7;
            canvas.DrawString(entry.Block.ToString("X3"), x + 1, y + 1, 17, 9,
                HorizontalAlignment.Center, VerticalAlignment.Center);

            if (entry.XFlip || entry.YFlip)
            {
                canvas.FillColor = Color.FromArgb("#D0202A36");
                canvas.FillRectangle(x + 1, y + cell - 9, 13, 8);
                canvas.FontColor = Color.FromArgb("#FFE08A");
                canvas.FontSize = 6;
                canvas.DrawString($"{(entry.XFlip ? "X" : "")}{(entry.YFlip ? "Y" : "")}",
                    x + 1, y + cell - 9, 13, 8, HorizontalAlignment.Center, VerticalAlignment.Center);
            }

            if (entry.Solidity1 != 0 || entry.Solidity2 != 0)
            {
                canvas.FillColor = Color.FromArgb("#D0202A36");
                canvas.FillRectangle(x + cell - 10, y + cell - 9, 9, 8);
                canvas.FontColor = Colors.White;
                canvas.FontSize = 6;
                canvas.DrawString($"{entry.Solidity1}{entry.Solidity2}", x + cell - 10, y + cell - 9, 9, 8,
                    HorizontalAlignment.Center, VerticalAlignment.Center);
            }

            if (workspace.SelectedChunkCellIndex == i)
            {
                canvas.StrokeColor = Color.FromArgb("#FFD166");
                canvas.StrokeSize = 2.5f;
                canvas.DrawRectangle(x + 1, y + 1, cell - 3, cell - 3);
            }
        }

        canvas.StrokeColor = Color.FromArgb("#DCE5F0");
        canvas.StrokeSize = 1.5f;
        canvas.DrawRectangle(0, 0, 8 * cell, 8 * cell);
        canvas.FontColor = Color.FromArgb("#F0F4FA");
        canvas.FontSize = 11;
        canvas.DrawString($"Chunk {index:X2} • grade 8×8 • 64 células", 0, 8 * cell + 4, 8 * cell, 18,
            HorizontalAlignment.Left, VerticalAlignment.Center);
    }

'''
drawable = drawable[:start] + new_method + drawable[end:]
drawable_path.write_text(drawable, encoding="utf-8")

# Keep the preview helpers in the drawable itself, after the 8x8 grid renderer.
if "private void DrawTilePreview(" not in drawable:
    if drawable.count("    private static Color TileColor(ushort id)\n") != 1:
        raise SystemExit("Ponto de inserção dos helpers de preview não encontrado")
    drawable = drawable.replace("    private static Color TileColor(ushort id)\n", "    private void DrawBlockPreview(ICanvas canvas, byte[,] art, uint[] palette, BlockPattern block,\n        float x, float y, float size, bool flipX, bool flipY)\n    {\n        float half = size / 2f;\n        for (int py = 0; py < 2; py++)\n        for (int px = 0; px < 2; px++)\n        {\n            TilePattern tile = block.Get(flipX ? 1 - px : px, flipY ? 1 - py : py);\n            tile = tile with { XFlip = tile.XFlip ^ flipX, YFlip = tile.YFlip ^ flipY };\n            DrawTilePreview(canvas, art, palette, tile, x + px * half, y + py * half, half);\n        }\n    }\n\n    private void DrawTilePreview(ICanvas canvas, byte[,] art, uint[] palette, TilePattern tile,\n        float x, float y, float size)\n    {\n        const int tileSize = 8;\n        int tilesPerRow = art.GetLength(0) / tileSize;\n        int tileCount = tilesPerRow * (art.GetLength(1) / tileSize);\n        if (tilesPerRow <= 0 || tile.Tile >= tileCount)\n        {\n            canvas.FillColor = TileColor(tile.Tile);\n            canvas.FillRectangle(x, y, size, size);\n            return;\n        }\n        int tileX = (tile.Tile % tilesPerRow) * tileSize;\n        int tileY = (tile.Tile / tilesPerRow) * tileSize;\n        float pixelSize = size / tileSize;\n        Color[] colors = GetPaletteColors(palette);\n        for (int py = 0; py < tileSize; py++)\n        for (int px = 0; px < tileSize; px++)\n        {\n            int sx = tileX + (tile.XFlip ? tileSize - 1 - px : px);\n            int sy = tileY + (tile.YFlip ? tileSize - 1 - py : py);\n            byte pixel = (byte)(art[sx, sy] & 0x0F);\n            if (pixel == 0) continue;\n            int ci = (tile.Palette * 16 + pixel) % colors.Length;\n            canvas.FillColor = colors[ci];\n            canvas.FillRectangle(x + px * pixelSize, y + py * pixelSize, pixelSize + 0.05f, pixelSize + 0.05f);\n        }\n    }\n\n" + "    private static Color TileColor(ushort id)\n", 1)
    drawable_path.write_text(drawable, encoding="utf-8")

# Incremento de versão após os patches 1.9–2.1.
projects = list(root.rglob("SonLVL.Mobile.csproj"))
if len(projects) != 1:
    raise SystemExit(f"csproj: esperado 1, encontrado {len(projects)}")
project = projects[0]
csproj = project.read_text(encoding="utf-8")
import re
csproj, version_count = re.subn(r"<ApplicationDisplayVersion>[^<]+</ApplicationDisplayVersion>",
    "<ApplicationDisplayVersion>2.2.0</ApplicationDisplayVersion>", csproj, count=1)
csproj, code_count = re.subn(r"<ApplicationVersion>\d+</ApplicationVersion>",
    "<ApplicationVersion>69</ApplicationVersion>", csproj, count=1)
if version_count != 1 or code_count != 1:
    raise SystemExit("Campos de versão Android não encontrados")
project.write_text(csproj, encoding="utf-8")

(root / "CHANGELOG-2.2.0.md").write_text("""# SonLVL Mobile 2.2.0

## Editor visual de Chunks

- A grade 8×8 destaca a célula selecionada e exibe o índice hexadecimal do bloco.
- A prévia continua renderizando a arte real do bloco, incluindo os flips da instância.
- Indicadores compactos mostram Flip X/Y e os dois valores de solidez.
- O status identifica linha, coluna, bloco, flips e solidez da célula selecionada.
- Novos atalhos alternam Flip X e Flip Y sem abrir diálogos.
- Os atalhos Solidez 1 e Solidez 2 percorrem os valores 0–3.
- As alterações usam o fluxo normal de dados alterados e permanecem disponíveis para exportação.
- A versão Android foi incrementada para 2.2.0 (versionCode 69).

## Escopo

Melhoria do editor SonLVL Mobile. Não adiciona compatibilidade de jogo Sonic.
""", encoding="utf-8")

status = root / "PORT_STATUS.md"
if status.exists():
    s = status.read_text(encoding="utf-8")
    s += "\n\n## v2.2.0\n\n- Grade visual de Chunks com indicadores de bloco, flips X/Y e solidez; atalhos rápidos para alternar flips e percorrer os níveis de solidez.\n"
    status.write_text(s, encoding="utf-8")

print("Editor visual de Chunks aplicado; versão 2.2.0.")
