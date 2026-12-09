using SonLVL.Core.Formats;
using SonLVL.Mobile.Editor;
using SixLabors.ImageSharp;
using SixLabors.ImageSharp.PixelFormats;
using System.IO.Compression;

namespace SonLVL.Mobile;

public sealed partial class MainPage
{
    private async Task CreateLevel()
    {
        string? w = await DisplayPromptAsync("Nova fase", "Largura em células (S3K: até 200):", initialValue: "32", keyboard: Keyboard.Numeric);
        if (w is null) return;
        string? h = await DisplayPromptAsync("Nova fase", "Altura em células (S3K: até 32):", initialValue: "8", keyboard: Keyboard.Numeric);
        if (h is null) return;
        if (!int.TryParse(w, out int width) || !int.TryParse(h, out int height) || width is < 1 or > 200 || height is < 1 or > 32)
        { await DisplayAlert("Dimensões", "Use largura 1–200 e altura 1–32.", "OK"); return; }
        string choice = await DisplayActionSheet("Formato", "Cancelar", null, "Sonic 1", "Sonic 2", "Sonic 3 & Knuckles");
        if (choice == "Cancelar" || string.IsNullOrEmpty(choice)) return;
        LayoutGameFormat format = choice == "Sonic 1" ? LayoutGameFormat.Sonic1Separate : choice == "Sonic 2" ? LayoutGameFormat.Sonic2Combined : LayoutGameFormat.Sonic3KCombined;
        if ((format == LayoutGameFormat.Sonic1Separate && (width > 64 || height > 8)) ||
            (format == LayoutGameFormat.Sonic2Combined && (width != 128 || height != 16)))
        { await DisplayAlert("Formato", choice == "Sonic 1" ? "Sonic 1 aceita até 64×8." : "Sonic 2 exige exatamente 128×16.", "OK"); return; }
        _workspace.CreateNewLevel(width, height, format);
        _modeLabel.Text = "Modo: Nova fase";
        _fileLabel.Text = $"Layout vazio • {width}×{height}";
        _canvas.Invalidate();
    }

    private async Task AddObject()
    {
        string? xs = await DisplayPromptAsync("Adicionar objeto", "X:", initialValue: "128", keyboard: Keyboard.Numeric);
        if (xs is null) return;
        string? ys = await DisplayPromptAsync("Adicionar objeto", "Y:", initialValue: "128", keyboard: Keyboard.Numeric);
        if (ys is null) return;
        string? ids = await DisplayPromptAsync("Adicionar objeto", "ID hexadecimal:", initialValue: "00", maxLength: 2);
        if (ids is null) return;
        string? sub = await DisplayPromptAsync("Adicionar objeto", "Subtipo hexadecimal:", initialValue: "00", maxLength: 2);
        if (sub is null) return;
        if (!int.TryParse(xs, out int x) || !int.TryParse(ys, out int y) ||
            !byte.TryParse(ids, System.Globalization.NumberStyles.HexNumber, null, out byte id) ||
            !byte.TryParse(sub, System.Globalization.NumberStyles.HexNumber, null, out byte subtype))
        { await DisplayAlert("Dados inválidos", "Coordenadas numéricas e ID/subtipo hexadecimais são necessários.", "OK"); return; }
        _workspace.AddObject(new LevelObject(x, y, id, subtype, false, false, false));
        _workspace.SetMode(EditorMode.Objects);
        _canvas.Invalidate();
    }

    private async Task DeleteObject()
    {
        if (!_workspace.DeleteSelectedObject()) await DisplayAlert("Objetos", "Selecione um objeto primeiro.", "OK");
        _canvas.Invalidate();
    }

    private async Task EditLayoutCell()
    {
        if (_workspace.Layout is null) { await DisplayAlert("Layout", "Crie ou carregue uma fase primeiro.", "OK"); return; }
        string? xs = await DisplayPromptAsync("Editar célula", "Coluna X:", initialValue: "0", keyboard: Keyboard.Numeric);
        if (xs is null) return;
        string? ys = await DisplayPromptAsync("Editar célula", "Linha Y:", initialValue: "0", keyboard: Keyboard.Numeric);
        if (ys is null) return;
        string? vs = await DisplayPromptAsync("Editar célula", "ID do chunk:", initialValue: "0", keyboard: Keyboard.Numeric);
        if (vs is null) return;
        if (!int.TryParse(xs, out int x) || !int.TryParse(ys, out int y) || !ushort.TryParse(vs, out ushort id))
        { await DisplayAlert("Layout", "Use valores numéricos válidos.", "OK"); return; }
        bool bg = _workspace.Mode == EditorMode.Background;
        ushort[,] plane = bg ? _workspace.Layout.Background : _workspace.Layout.Foreground;
        if ((uint)x >= (uint)plane.GetLength(0) || (uint)y >= (uint)plane.GetLength(1) ||
            (_workspace.Chunks.Count > 0 && id >= _workspace.Chunks.Count))
        { await DisplayAlert("Layout", "Célula ou ID de chunk fora do intervalo.", "OK"); return; }
        _workspace.SetLayoutCell(bg, x, y, id);
        RefreshSceneAfterEdit();
    }

    private async Task DeleteChunk()
    {
        if (_workspace.Chunks.Count <= 1) { await DisplayAlert("Chunks", "Carregue uma fase com pelo menos dois chunks.", "OK"); return; }
        string? value = await DisplayPromptAsync("Excluir chunk", $"Índice (0–{_workspace.Chunks.Count - 1}):", initialValue: Math.Max(0, _workspace.SelectedChunkIndex).ToString(), keyboard: Keyboard.Numeric);
        if (value is null) return;
        if (!int.TryParse(value, out int index) || !_workspace.DeleteChunk(index))
        { await DisplayAlert("Chunks", "Índice inválido.", "OK"); return; }
        RefreshSceneAfterEdit();
    }

    private async Task EditChunk()
    {
        if (_workspace.Chunks.Count == 0 || _workspace.Blocks.Count == 0) { await DisplayAlert("Chunks", "Abra uma fase com dados de blocos e chunks.", "OK"); return; }
        async Task<int?> Ask(string title, string initial)
        {
            string? value = await DisplayPromptAsync("Editar chunk", title, initialValue: initial, keyboard: Keyboard.Numeric);
            return int.TryParse(value, out int n) ? n : null;
        }
        int? c = await Ask("Índice do chunk", Math.Max(0, _workspace.SelectedChunkIndex).ToString()); if (c is null) return;
        int? x = await Ask("Coluna 0–7", "0"); if (x is null) return;
        int? y = await Ask("Linha 0–7", "0"); if (y is null) return;
        int? b = await Ask($"ID do bloco 0–{_workspace.Blocks.Count - 1}", "0"); if (b is null) return;
        if (!_workspace.SetChunkBlock(c.Value, x.Value, y.Value, (ushort)b.Value))
        { await DisplayAlert("Chunks", "Dados fora do intervalo.", "OK"); return; }
        RefreshSceneAfterEdit();
    }

    private async Task EditBlock()
    {
        if (_workspace.Blocks.Count == 0) { await DisplayAlert("Blocos", "Abra uma fase com blocos.", "OK"); return; }
        string? value = await DisplayPromptAsync("Editar bloco", $"Índice (0–{_workspace.Blocks.Count - 1}):", initialValue: Math.Max(0, _workspace.SelectedBlockIndex).ToString(), keyboard: Keyboard.Numeric);
        if (value is null) return;
        if (!int.TryParse(value, out int index) || (uint)index >= (uint)_workspace.Blocks.Count) return;
        BlockPattern block = _workspace.Blocks[index];
        async Task<ushort?> Tile(string name, ushort old)
        {
            string? v = await DisplayPromptAsync("Editar bloco", $"{name} (0–2047):", initialValue: old.ToString(), keyboard: Keyboard.Numeric);
            return ushort.TryParse(v, out ushort n) && n <= 2047 ? n : null;
        }
        var a = await Tile("Tile superior esquerdo", block.TopLeft.Tile); if (a is null) return;
        var b = await Tile("Tile superior direito", block.TopRight.Tile); if (b is null) return;
        var c = await Tile("Tile inferior esquerdo", block.BottomLeft.Tile); if (c is null) return;
        var d = await Tile("Tile inferior direito", block.BottomRight.Tile); if (d is null) return;
        _workspace.SetBlockTiles(index, a.Value, b.Value, c.Value, d.Value);
        RefreshSceneAfterEdit();
    }

    private async Task ExportEditorData()
    {
        try
        {
            string path = Path.Combine(FileSystem.CacheDirectory, "SonLVL-Editor-Data.zip");
            if (File.Exists(path)) File.Delete(path);
            using var zip = ZipFile.Open(path, ZipArchiveMode.Create);
            if (_workspace.Layout is not null && _workspace.LayoutFormat is not null)
            {
                var layout = LayoutCodec.Write(_workspace.Layout, _workspace.LayoutFormat.Value);
                AddEntry(zip, "Layout_FG.bin", layout.Foreground);
                if (layout.Background is not null) AddEntry(zip, "Layout_BG.bin", layout.Background);
            }
            if (_workspace.Blocks.Count > 0) AddEntry(zip, "Blocks.bin", ChunkBlockWriter.WriteBlocks(_workspace.Blocks));
            if (_workspace.Chunks.Count > 0) AddEntry(zip, "Chunks.bin", ChunkBlockWriter.WriteChunks(_workspace.Chunks));
            if (_workspace.Objects.Count > 0) AddEntry(zip, "Objects_S3K.bin", ObjectLayoutCodec.WriteSonic3K(_workspace.Objects));
            if (_workspace.ArtPixels is { } art) AddEntry(zip, "Art_4bpp.bin", EncodeArt(art));
            await Share.Default.RequestAsync(new ShareFileRequest { Title = "Exportar dados editados SonLVL", File = new ShareFile(path) });
        }
        catch (Exception ex) { await DisplayAlert("Exportação", ex.Message, "OK"); }
    }

    private static void AddEntry(ZipArchive zip, string name, byte[] bytes)
    {
        using var stream = zip.CreateEntry(name, CompressionLevel.Optimal).Open();
        stream.Write(bytes, 0, bytes.Length);
    }

    private static byte[] EncodeArt(byte[,] pixels)
    {
        int width = pixels.GetLength(0), height = pixels.GetLength(1);
        if (width % 8 != 0 || height % 8 != 0) throw new InvalidDataException("A textura deve ter dimensões múltiplas de 8.");
        var bytes = new byte[(width / 8) * (height / 8) * 32];
        int tile = 0;
        for (int ty = 0; ty < height; ty += 8)
        for (int tx = 0; tx < width; tx += 8, tile++)
        for (int y = 0; y < 8; y++)
        for (int x = 0; x < 8; x += 2)
            bytes[tile * 32 + y * 4 + x / 2] = (byte)(((pixels[tx + x, ty + y] & 15) << 4) | (pixels[tx + x + 1, ty + y] & 15));
        return bytes;
    }

    private async Task ImportImageTexture(byte[] bytes, string fileName)
    {
        using var image = await Image.LoadAsync<Rgba32>(bytes);
        if (image.Width > 4096 || image.Height > 4096) throw new InvalidDataException("Imagem acima do limite de 4096×4096.");
        int width = (image.Width + 7) / 8 * 8, height = (image.Height + 7) / 8 * 8;
        var pixels = new byte[width, height];
        uint[] palette = _workspace.ArtPalette.Length >= 16 ? _workspace.ArtPalette : GenesisArtCodec.CreateDefaultPalette();
        for (int y = 0; y < image.Height; y++)
        for (int x = 0; x < image.Width; x++)
        {
            Rgba32 px = image[x, y]; int best = 0; long bestDistance = long.MaxValue;
            for (int c = 0; c < 16; c++)
            {
                uint color = palette[c];
                int r = (int)(color >> 16 & 255), g = (int)(color >> 8 & 255), b = (int)(color & 255);
                long dr = px.R - r, dg = px.G - g, db = px.B - b;
                long distance = 3 * dr * dr + 4 * dg * dg + 2 * db * db;
                if (distance < bestDistance) { bestDistance = distance; best = c; }
            }
            pixels[x, y] = (byte)best;
        }
        _workspace.SetArt(pixels, palette);
        _modeLabel.Text = "Modo: Textura convertida para 4bpp";
        _fileLabel.Text = $"{fileName} • {image.Width}×{image.Height} • {width / 8 * (height / 8)} tiles";
        _canvas.Invalidate();
    }

    private void RefreshSceneAfterEdit()
    {
        if (_workspace.Layout is not null && _workspace.ArtPixels is not null && _workspace.Blocks.Count > 0 && _workspace.Chunks.Count > 0)
        {
            byte[,] fg = LevelSceneComposer.ComposeForeground(_workspace.Layout, _workspace.ArtPixels, _workspace.Blocks, _workspace.Chunks);
            byte[,] bg = LevelSceneComposer.ComposeBackground(_workspace.Layout, _workspace.ArtPixels, _workspace.Blocks, _workspace.Chunks);
            _workspace.SetScenes(fg, bg);
        }
        _canvas.Invalidate();
    }
}
