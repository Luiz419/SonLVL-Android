from pathlib import Path

root = Path("source")
files = list(root.rglob("PixelCanvasDrawable.cs"))
if len(files) != 1:
    raise SystemExit(f"PixelCanvasDrawable: esperado 1 arquivo, encontrado {len(files)}")
path = files[0]
text = path.read_text(encoding="utf-8")

old_block = """            for (int n = 0; n < 4; n++)
            {
                canvas.FillColor = TileColor(t[n].Tile);
                canvas.FillRectangle(x + (n % 2) * cell, y + (n / 2) * cell, cell - 1, cell - 1);
            }
"""
new_block = """            for (int n = 0; n < 4; n++)
            {
                float tileX = x + (n % 2) * cell;
                float tileY = y + (n / 2) * cell;
                if (workspace.ArtPixels is { } art && workspace.ArtPalette.Length > 0)
                    DrawTilePreview(canvas, art, workspace.ArtPalette, t[n], tileX, tileY, cell - 1);
                else
                {
                    canvas.FillColor = TileColor(t[n].Tile);
                    canvas.FillRectangle(tileX, tileY, cell - 1, cell - 1);
                }
            }
"""
if "private void DrawTilePreview(" not in text:
    if old_block not in text:
        raise SystemExit("Renderização antiga do catálogo de blocos não encontrada")
    text = text.replace(old_block, new_block, 1)

old_chunk = """            canvas.FillColor = TileColor(chunk[i].Block);
            canvas.FillRectangle(x, y, cell - 1, cell - 1);
"""
new_chunk = """            ChunkBlockEntry entry = chunk[i];
            if (workspace.ArtPixels is { } art && workspace.ArtPalette.Length > 0 && entry.Block < workspace.Blocks.Count)
                DrawBlockPreview(canvas, art, workspace.ArtPalette, workspace.Blocks[entry.Block], x, y, cell - 1, entry.XFlip, entry.YFlip);
            else
            {
                canvas.FillColor = TileColor(entry.Block);
                canvas.FillRectangle(x, y, cell - 1, cell - 1);
            }
"""
if "DrawBlockPreview(canvas, art, workspace.ArtPalette" not in text:
    if old_chunk not in text:
        raise SystemExit("Renderização antiga das células de chunk não encontrada")
    text = text.replace(old_chunk, new_chunk, 1)

marker = "    private void DrawTilePreview(ICanvas canvas, byte[,] art, uint[] palette, TilePattern tile,\n"
helpers = """    private void DrawBlockPreview(ICanvas canvas, byte[,] art, uint[] palette, BlockPattern block,
        float x, float y, float size, bool flipX, bool flipY)
    {
        float half = size / 2f;
        for (int py = 0; py < 2; py++)
        {
            for (int px = 0; px < 2; px++)
            {
                TilePattern tile = block.Get(flipX ? 1 - px : px, flipY ? 1 - py : py);
                tile = tile with { XFlip = tile.XFlip ^ flipX, YFlip = tile.YFlip ^ flipY };
                DrawTilePreview(canvas, art, palette, tile, x + px * half, y + py * half, half);
            }
        }
    }

    private void DrawTilePreview(ICanvas canvas, byte[,] art, uint[] palette, TilePattern tile,
        float x, float y, float size)
    {
        const int tileSize = 8;
        int tilesPerRow = art.GetLength(0) / tileSize;
        int tileRows = art.GetLength(1) / tileSize;
        int tileCount = tilesPerRow * tileRows;
        if (tilesPerRow <= 0 || tile.Tile >= tileCount)
        {
            canvas.FillColor = TileColor(tile.Tile);
            canvas.FillRectangle(x, y, size, size);
            return;
        }

        int tileX = (tile.Tile % tilesPerRow) * tileSize;
        int tileY = (tile.Tile / tilesPerRow) * tileSize;
        float pixelSize = size / tileSize;
        Color[] colors = GetPaletteColors(palette);
        for (int py = 0; py < tileSize; py++)
        {
            int sourceY = tileY + (tile.YFlip ? tileSize - 1 - py : py);
            for (int px = 0; px < tileSize; px++)
            {
                int sourceX = tileX + (tile.XFlip ? tileSize - 1 - px : px);
                byte pixel = (byte)(art[sourceX, sourceY] & 0x0F);
                if (pixel == 0) continue;
                int colorIndex = (tile.Palette * 16 + pixel) % colors.Length;
                canvas.FillColor = colors[colorIndex];
                canvas.FillRectangle(x + px * pixelSize, y + py * pixelSize,
                    pixelSize + 0.05f, pixelSize + 0.05f);
            }
        }
    }

"""
if "private void DrawBlockPreview(" not in text:
    if marker not in text:
        raise SystemExit("Ponto de inserção dos renderizadores não encontrado")
    text = text.replace(marker, helpers + marker, 1)

path.write_text(text, encoding="utf-8")

projects = list(root.rglob("SonLVL.Mobile.csproj"))
if len(projects) != 1:
    raise SystemExit(f"SonLVL.Mobile.csproj: esperado 1 arquivo, encontrado {len(projects)}")
project = projects[0]
project_text = project.read_text(encoding="utf-8")
project_text = project_text.replace("<ApplicationDisplayVersion>1.8.0</ApplicationDisplayVersion>", "<ApplicationDisplayVersion>1.9.0</ApplicationDisplayVersion>")
project_text = project_text.replace("<ApplicationVersion>65</ApplicationVersion>", "<ApplicationVersion>66</ApplicationVersion>")
project.write_text(project_text, encoding="utf-8")

(root / "CHANGELOG-1.9.0.md").write_text("""# SonLVL Mobile 1.9.0

## Pré-visualização real de Blocks e Chunks

- O catálogo de Blocks passa a desenhar os pixels reais dos quatro tiles de cada bloco quando arte e paleta estão carregadas.
- A prévia respeita índice do tile, banco de paleta e flips X/Y individuais.
- O catálogo de Chunks passa a compor cada célula com o bloco correspondente, em vez de usar apenas uma cor indicativa.
- A prévia dos Chunks respeita os flips X/Y aplicados à instância do bloco.
- Quando a arte/paleta não estiver disponível ou o índice estiver fora do intervalo, permanece uma prévia de fallback.
- A versão Android foi incrementada para 1.9.0 (versionCode 66).

## Escopo

Esta atualização melhora a visualização do editor SonLVL Mobile. Não adiciona compatibilidade de jogo Sonic.
""", encoding="utf-8")

status = root / "PORT_STATUS.md"
if status.exists():
    status_text = status.read_text(encoding="utf-8")
    status_text += "\n\n## v1.9.0\n\n- Catálogos de Blocks e Chunks renderizam prévias baseadas nos pixels reais da arte e na paleta carregada, incluindo flips X/Y.\n"
    status.write_text(status_text, encoding="utf-8")

print("Pré-visualização real de Blocks/Chunks aplicada; versão 1.9.0.")
